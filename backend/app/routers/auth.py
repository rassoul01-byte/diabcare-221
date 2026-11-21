"""AUT-01 à AUT-05 : inscription, OTP, connexion (verrouillage), refresh rotatif, déconnexion, mot de passe oublié."""
from __future__ import annotations

import re
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.audit import audit, safe_ip
from app.core.config import settings
from app.core.deps import DB, User, client_ip
from app.core.errors import AppError
from app.core.security import (DUMMY_HASH, create_access_token, hash_otp, hash_password, new_otp,
                               new_refresh_token, now, otp_matches, sha256, verify_password)
from app.db.session import all_, one, run
from app.services.notifications import send_email, send_sms

router = APIRouter(prefix="/auth", tags=["Authentification"])
PHONE_RE = re.compile(r"^\+?[0-9]{9,15}$")


def normalize_phone(v: str | None) -> str | None:
    if not v:
        return None
    v = re.sub(r"[\s.-]", "", v)
    if re.fullmatch(r"7[05678]\d{7}", v):      # numéro mobile sénégalais sans indicatif
        v = "+221" + v
    if not PHONE_RE.fullmatch(v):
        raise ValueError("Numéro de téléphone invalide")
    return v if v.startswith("+") else "+" + v


def check_password(v: str) -> str:
    if len(v) < 10:
        raise ValueError("Le mot de passe doit contenir au moins 10 caractères")
    if not (re.search(r"[A-Za-z]", v) and re.search(r"\d", v)):
        raise ValueError("Le mot de passe doit contenir au moins une lettre et un chiffre")
    return v


class ProInfos(BaseModel):
    nom: str = Field(min_length=1, max_length=100)
    prenom: str = Field(min_length=1, max_length=100)
    categorie: Literal["MEDECIN", "ENDOCRINOLOGUE", "INFIRMIER", "DIETETICIEN"]
    specialite: str = Field(min_length=2, max_length=100)
    numero_ordre: str = Field(min_length=3, max_length=50)
    structure: str | None = Field(default=None, max_length=150)
    justificatif_url: str | None = Field(default=None, max_length=500)


class RegisterIn(BaseModel):
    email: EmailStr | None = None
    telephone: str | None = None
    mot_de_passe: str
    role: Literal["PATIENT", "PROFESSIONNEL"]
    professionnel: ProInfos | None = None

    _p = field_validator("telephone")(classmethod(lambda cls, v: normalize_phone(v)))
    _m = field_validator("mot_de_passe")(classmethod(lambda cls, v: check_password(v)))

    @model_validator(mode="after")
    def _check(self):
        if not self.email and not self.telephone:
            raise ValueError("Un e-mail ou un numéro de téléphone est requis")
        if self.role == "PROFESSIONNEL" and not self.professionnel:
            raise ValueError("Les informations professionnelles sont requises")
        return self


class OtpIn(BaseModel):
    identifiant: str
    code: str = Field(pattern=r"^\d{6}$")


class LoginIn(BaseModel):
    identifiant: str = Field(description="E-mail ou téléphone")
    mot_de_passe: str


class RefreshIn(BaseModel):
    refresh_token: str | None = None  # facultatif pour le web : lu dans le cookie httpOnly


COOKIE = "dc_refresh"


def _set_cookie(response: Response, token: str) -> None:
    """Le client web ne manipule jamais le refresh token : cookie httpOnly, SameSite=Strict, limité aux routes d'auth."""
    response.set_cookie(COOKIE, token, max_age=settings.refresh_token_days * 86400, httponly=True,
                        secure=settings.env == "prod", samesite="strict", path="/api/v1/auth")


def _token_from(body: RefreshIn | None, request: Request) -> str:
    tok = (body.refresh_token if body else None) or request.cookies.get(COOKIE)
    if not tok:
        raise AppError(401, "UNAUTHENTICATED", "Session absente")
    return tok


class ForgotIn(BaseModel):
    identifiant: str


class ResetIn(BaseModel):
    identifiant: str
    code: str = Field(pattern=r"^\d{6}$")
    nouveau_mot_de_passe: str
    _m = field_validator("nouveau_mot_de_passe")(classmethod(lambda cls, v: check_password(v)))


def _find_user(db, identifiant: str) -> dict | None:
    ident = identifiant.strip().lower()
    if "@" not in ident:
        try:
            ident = normalize_phone(ident) or ident
        except ValueError:
            return None
    return one(db, "SELECT * FROM utilisateur WHERE (lower(email)=:i OR telephone=:i) AND statut <> 'SUPPRIME'", i=ident)


def _send_otp(db, user: dict, finalite: str) -> str:
    code = new_otp()
    otp = one(db, "INSERT INTO code_otp (id_utilisateur, finalite, code_hash, expire_le) VALUES (:u,:f,'',:e) RETURNING id_otp",
              u=user["id_utilisateur"], f=finalite, e=now() + timedelta(minutes=settings.reset_minutes if finalite == "REINITIALISATION" else settings.otp_minutes))
    run(db, "UPDATE code_otp SET code_hash=:h WHERE id_otp=:i", h=hash_otp(code, str(otp["id_otp"])), i=otp["id_otp"])
    # invalide les codes précédents de même finalité
    run(db, "UPDATE code_otp SET utilise_le=now() WHERE id_utilisateur=:u AND finalite=:f AND id_otp<>:i AND utilise_le IS NULL",
        u=user["id_utilisateur"], f=finalite, i=otp["id_otp"])
    msg = f"Votre code DiabCare 221 : {code}. Il expire dans {settings.otp_minutes if finalite != 'REINITIALISATION' else settings.reset_minutes} minutes. Ne le partagez jamais."
    if user.get("telephone"):
        send_sms(user["telephone"], msg)
    if user.get("email"):
        send_email(user["email"], "Votre code DiabCare 221", msg)
    return code


def _check_otp(db, user: dict, finalite: str, code: str) -> None:
    otp = one(db, """SELECT * FROM code_otp WHERE id_utilisateur=:u AND finalite=:f AND utilise_le IS NULL
                     ORDER BY created_at DESC LIMIT 1 FOR UPDATE""", u=user["id_utilisateur"], f=finalite)
    if not otp or otp["expire_le"] < now():
        raise AppError(400, "OTP_EXPIRED", "Code expiré : demandez-en un nouveau")
    if otp["essais"] >= settings.otp_max_essais:
        raise AppError(400, "OTP_LOCKED", "Nombre d'essais dépassé : demandez un nouveau code")
    if not otp_matches(code, str(otp["id_otp"]), otp["code_hash"]):
        run(db, "UPDATE code_otp SET essais = essais + 1 WHERE id_otp=:i", i=otp["id_otp"])
        restant = settings.otp_max_essais - otp["essais"] - 1
        # on valide la transaction pour conserver le compteur d'essais malgré l'erreur
        db.commit()
        raise AppError(400, "OTP_INVALID", f"Code incorrect ({restant} essai(s) restant(s))")
    run(db, "UPDATE code_otp SET utilise_le=now() WHERE id_otp=:i", i=otp["id_otp"])


def _issue_tokens(db, user: dict, request: Request, response: Response | None = None) -> dict:
    refresh = new_refresh_token()
    if response is not None:
        _set_cookie(response, refresh)
    run(db, """INSERT INTO session_refresh (id_utilisateur, jeton_hash, expire_le, agent, adresse_ip)
               VALUES (:u, :h, :e, :a, CAST(:ip AS INET))""",
        u=user["id_utilisateur"], h=sha256(refresh), e=now() + timedelta(days=settings.refresh_token_days),
        a=(request.headers.get("user-agent") or "")[:255], ip=safe_ip(client_ip(request)))
    return {"access_token": create_access_token(user["id_utilisateur"], user["role"]), "refresh_token": refresh,
            "token_type": "bearer", "expires_in": settings.access_token_minutes * 60, "role": user["role"]}


@router.post("/register", status_code=201, summary="AUT-01 Inscription")
def register(body: RegisterIn, db: DB, request: Request):
    email = body.email.lower() if body.email else None
    if one(db, "SELECT 1 AS x FROM utilisateur WHERE lower(email)=:e OR telephone=:t", e=email, t=body.telephone):
        raise AppError(409, "ALREADY_EXISTS", "Un compte existe déjà avec cet e-mail ou ce téléphone")
    user = one(db, """INSERT INTO utilisateur (email, telephone, mot_de_passe_hash, role) VALUES (:e,:t,:h,:r)
                      RETURNING id_utilisateur, email, telephone, role""",
               e=email, t=body.telephone, h=hash_password(body.mot_de_passe), r=body.role)
    if body.role == "PROFESSIONNEL":
        p = body.professionnel
        if one(db, "SELECT 1 AS x FROM professionnel_sante WHERE numero_ordre=:n", n=p.numero_ordre):
            raise AppError(409, "ALREADY_EXISTS", "Ce numéro d'ordre est déjà enregistré")
        run(db, """INSERT INTO professionnel_sante (id_professionnel, nom, prenom, categorie, specialite, numero_ordre, structure, justificatif_url)
                   VALUES (:id,:n,:p,:c,:s,:o,:st,:j)""", id=user["id_utilisateur"], n=p.nom, p=p.prenom, c=p.categorie,
            s=p.specialite, o=p.numero_ordre, st=p.structure, j=p.justificatif_url)
    run(db, "INSERT INTO preference_notification (id_utilisateur) VALUES (:u)", u=user["id_utilisateur"])
    code = _send_otp(db, user, "ACTIVATION")
    audit(db, "INSCRIPTION", user_id=user["id_utilisateur"], entite="utilisateur", id_entite=user["id_utilisateur"],
          details={"role": body.role}, ip=client_ip(request))
    out = {"id": str(user["id_utilisateur"]), "statut": "EN_ATTENTE", "message": "Un code de vérification vous a été envoyé"}
    if settings.expose_otp and settings.env != "prod":
        out["dev_otp"] = code
    return out


@router.post("/verify-otp", summary="AUT-02 Vérification du code")
def verify_otp(body: OtpIn, db: DB, request: Request, response: Response):
    user = _find_user(db, body.identifiant)
    if not user or user["statut"] != "EN_ATTENTE":
        raise AppError(400, "OTP_INVALID", "Code invalide")
    _check_otp(db, user, "ACTIVATION", body.code)
    if settings.validation_comptes and user["role"] == "PATIENT":
        # contact vérifié, mais l'accès n'est ouvert qu'après validation par un administrateur
        run(db, "UPDATE utilisateur SET statut='A_VALIDER', telephone_verifie = (telephone IS NOT NULL) WHERE id_utilisateur=:u",
            u=user["id_utilisateur"])
        audit(db, "COMPTE_A_VALIDER", user_id=user["id_utilisateur"], entite="utilisateur", id_entite=user["id_utilisateur"], ip=client_ip(request))
        _prevenir_admins(db, user)
        return {"statut": "A_VALIDER",
                "message": "Votre adresse est vérifiée. Votre compte doit maintenant être validé par l'administrateur : "
                           "vous recevrez un e-mail dès qu'il sera activé."}
    run(db, "UPDATE utilisateur SET statut='ACTIF', telephone_verifie = (telephone IS NOT NULL) WHERE id_utilisateur=:u", u=user["id_utilisateur"])
    audit(db, "ACTIVATION_COMPTE", user_id=user["id_utilisateur"], entite="utilisateur", id_entite=user["id_utilisateur"], ip=client_ip(request))
    if user["role"] == "PROFESSIONNEL":
        _prevenir_admins(db, user)
    user["statut"] = "ACTIF"
    return _issue_tokens(db, user, request, response)


def _prevenir_admins(db, user: dict) -> None:
    """Prévient chaque administrateur actif (notification + e-mail) qu'un nouveau compte attend sa validation."""
    from app.services.notifications import notify, send_email
    qui = user.get("email") or user.get("telephone") or "un utilisateur"
    role = "soignant" if user["role"] == "PROFESSIONNEL" else "patient"
    titre = f"Nouveau compte {role} à valider"
    texte = f"{qui} vient de s'inscrire et attend votre validation."
    lien = f"{settings.public_url}/admin/utilisateurs" if settings.public_url else ""
    for a in all_(db, "SELECT id_utilisateur, email FROM utilisateur WHERE role='ADMIN' AND statut='ACTIF'"):
        notify(db, a["id_utilisateur"], "COMPTE_A_VALIDER", titre, texte, lien="/admin/utilisateurs?a_valider=1",
               cle=f"a_valider:{user['id_utilisateur']}:{a['id_utilisateur']}")
        if a["email"]:
            send_email(a["email"], f"DiabCare 221 — {titre}", f"{texte}\n\nValidez ou refusez ce compte depuis l'administration. {lien}".strip())


@router.post("/resend-otp", summary="Renvoyer un code d'activation")
def resend_otp(body: ForgotIn, db: DB):
    user = _find_user(db, body.identifiant)
    out = {"message": "Si le compte existe et n'est pas activé, un nouveau code a été envoyé"}
    if user and user["statut"] == "EN_ATTENTE":
        code = _send_otp(db, user, "ACTIVATION")
        if settings.expose_otp and settings.env != "prod":
            out["dev_otp"] = code
    return out


@router.post("/login", summary="AUT-03 Connexion")
def login(body: LoginIn, db: DB, request: Request, response: Response):
    ip = client_ip(request)
    user = _find_user(db, body.identifiant)
    if not user:
        verify_password(body.mot_de_passe, DUMMY_HASH)  # temps constant
        raise AppError(401, "BAD_CREDENTIALS", "Identifiant ou mot de passe incorrect")
    if user["verrouille_jusqua"] and user["verrouille_jusqua"] > now():
        minutes = int((user["verrouille_jusqua"] - now()).total_seconds() // 60) + 1
        raise AppError(423, "LOCKED", f"Compte verrouillé suite à plusieurs échecs. Réessayez dans {minutes} min")
    if not verify_password(body.mot_de_passe, user["mot_de_passe_hash"]):
        fails = user["tentatives_echec"] + 1
        lock = now() + timedelta(minutes=settings.lock_minutes) if fails >= settings.lock_after_failures else None
        run(db, "UPDATE utilisateur SET tentatives_echec=:f, verrouille_jusqua=:l WHERE id_utilisateur=:u",
            f=0 if lock else fails, l=lock, u=user["id_utilisateur"])
        audit(db, "ECHEC_CONNEXION", user_id=user["id_utilisateur"], entite="utilisateur", id_entite=user["id_utilisateur"],
              details={"tentatives": fails, "verrouille": bool(lock)}, ip=ip)
        db.commit()
        if lock:
            raise AppError(423, "LOCKED", f"Compte verrouillé {settings.lock_minutes} minutes après {settings.lock_after_failures} échecs")
        raise AppError(401, "BAD_CREDENTIALS", "Identifiant ou mot de passe incorrect")
    if user["statut"] == "EN_ATTENTE":
        raise AppError(403, "NOT_VERIFIED", "Compte non activé : saisissez le code reçu")
    if user["statut"] == "A_VALIDER":
        raise AppError(403, "PENDING_APPROVAL", "Votre compte est en attente de validation par l'administrateur. "
                                                "Vous recevrez un e-mail dès qu'il sera activé.")
    if user["statut"] != "ACTIF":
        raise AppError(403, "SUSPENDED", "Compte suspendu : contactez l'administrateur")
    run(db, "UPDATE utilisateur SET tentatives_echec=0, verrouille_jusqua=NULL WHERE id_utilisateur=:u", u=user["id_utilisateur"])
    if user["role"] == "ADMIN" and settings.admin_mfa:
        # double authentification : le mot de passe seul ne suffit pas pour un compte administrateur
        code = _send_otp(db, user, "CONNEXION")
        audit(db, "MFA_CODE_ENVOYE", user_id=user["id_utilisateur"], entite="utilisateur", id_entite=user["id_utilisateur"], ip=ip)
        out = {"mfa_requis": True, "message": "Un code de connexion vous a été envoyé"}
        if settings.expose_otp and settings.env != "prod":
            out["dev_otp"] = code
        return out
    return _complete_login(db, user, request, response)


def _complete_login(db, user: dict, request: Request, response: Response) -> dict:
    run(db, "UPDATE utilisateur SET derniere_connexion=now() WHERE id_utilisateur=:u", u=user["id_utilisateur"])
    audit(db, "CONNEXION", user_id=user["id_utilisateur"], entite="utilisateur", id_entite=user["id_utilisateur"], ip=client_ip(request))
    return _issue_tokens(db, user, request, response)


@router.post("/login/mfa", summary="AUT-03 Second facteur (administrateurs)")
def login_mfa(body: OtpIn, db: DB, request: Request, response: Response):
    user = _find_user(db, body.identifiant)
    if not user or user["statut"] != "ACTIF":
        raise AppError(400, "OTP_INVALID", "Code invalide")
    _check_otp(db, user, "CONNEXION", body.code)
    return _complete_login(db, user, request, response)


class PasswordChangeIn(BaseModel):
    ancien_mot_de_passe: str
    nouveau_mot_de_passe: str
    _m = field_validator("nouveau_mot_de_passe")(classmethod(lambda cls, v: check_password(v)))


@router.post("/password/change", summary="Changer son mot de passe (révoque les autres sessions)")
def change_password(body: PasswordChangeIn, request: Request, db: DB, user: User):
    u = one(db, "SELECT mot_de_passe_hash FROM utilisateur WHERE id_utilisateur=:u", u=user.id)
    if not verify_password(body.ancien_mot_de_passe, u["mot_de_passe_hash"]):
        raise AppError(400, "BAD_CREDENTIALS", "Mot de passe actuel incorrect")
    if body.ancien_mot_de_passe == body.nouveau_mot_de_passe:
        raise AppError(422, "INVALID", "Le nouveau mot de passe doit être différent de l'ancien")
    run(db, "UPDATE utilisateur SET mot_de_passe_hash=:h WHERE id_utilisateur=:u", h=hash_password(body.nouveau_mot_de_passe), u=user.id)
    cur = request.cookies.get(COOKIE)
    run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_utilisateur=:u AND revoque_le IS NULL AND jeton_hash <> :h",
        u=user.id, h=sha256(cur) if cur else "")
    audit(db, "CHANGEMENT_MDP", user_id=user.id, entite="utilisateur", id_entite=user.id, ip=user.ip)
    return {"message": "Mot de passe modifié. Vos autres appareils ont été déconnectés."}


@router.post("/refresh", summary="Renouvellement (rotation du jeton)")
def refresh(request: Request, response: Response, db: DB, body: RefreshIn | None = None):
    s = one(db, """SELECT s.*, u.role, u.statut FROM session_refresh s JOIN utilisateur u USING (id_utilisateur)
                   WHERE s.jeton_hash=:h FOR UPDATE OF s""", h=sha256(_token_from(body, request)))
    if not s:
        raise AppError(401, "UNAUTHENTICATED", "Session invalide")
    if s["revoque_le"] is not None:
        # réutilisation d'un jeton déjà tourné : vol probable → révocation de toutes les sessions
        run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_utilisateur=:u AND revoque_le IS NULL", u=s["id_utilisateur"])
        audit(db, "REUTILISATION_JETON", user_id=s["id_utilisateur"], ip=client_ip(request))
        db.commit()
        raise AppError(401, "UNAUTHENTICATED", "Session invalide")
    if s["expire_le"] < now() or s["statut"] != "ACTIF":
        raise AppError(401, "UNAUTHENTICATED", "Session expirée")
    run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_session=:i", i=s["id_session"])
    return _issue_tokens(db, {"id_utilisateur": s["id_utilisateur"], "role": s["role"]}, request, response)


@router.post("/logout", summary="AUT-04 Déconnexion")
def logout(request: Request, response: Response, db: DB, user: User, body: RefreshIn | None = None):
    tok = (body.refresh_token if body else None) or request.cookies.get(COOKIE)
    if tok:
        run(db, "UPDATE session_refresh SET revoque_le=now() WHERE jeton_hash=:h AND id_utilisateur=:u AND revoque_le IS NULL",
            h=sha256(tok), u=user.id)
    response.delete_cookie(COOKIE, path="/api/v1/auth")
    audit(db, "DECONNEXION", user_id=user.id, ip=user.ip)
    return {"message": "Déconnecté"}


@router.post("/password/forgot", summary="AUT-05 Mot de passe oublié")
def forgot(body: ForgotIn, db: DB, request: Request):
    user = _find_user(db, body.identifiant)
    out = {"message": "Si un compte correspond, un code de réinitialisation a été envoyé"}  # anti-énumération
    if user and user["statut"] in ("ACTIF", "EN_ATTENTE", "A_VALIDER"):
        code = _send_otp(db, user, "REINITIALISATION")
        audit(db, "DEMANDE_REINITIALISATION", user_id=user["id_utilisateur"], ip=client_ip(request))
        if settings.expose_otp and settings.env != "prod":
            out["dev_otp"] = code
    return out


@router.post("/password/reset", summary="AUT-05 Nouveau mot de passe")
def reset(body: ResetIn, db: DB, request: Request):
    user = _find_user(db, body.identifiant)
    if not user:
        raise AppError(400, "OTP_INVALID", "Code invalide")
    _check_otp(db, user, "REINITIALISATION", body.code)
    run(db, "UPDATE utilisateur SET mot_de_passe_hash=:h, tentatives_echec=0, verrouille_jusqua=NULL WHERE id_utilisateur=:u",
        h=hash_password(body.nouveau_mot_de_passe), u=user["id_utilisateur"])
    # ancien mot de passe invalidé + toutes les sessions révoquées
    run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_utilisateur=:u AND revoque_le IS NULL", u=user["id_utilisateur"])
    audit(db, "REINITIALISATION_MDP", user_id=user["id_utilisateur"], ip=client_ip(request))
    return {"message": "Mot de passe modifié. Vous pouvez vous connecter."}


@router.get("/me", summary="Utilisateur connecté")
def me(user: User, db: DB):
    base = {"id": user.id, "role": user.role, "email": user.email, "telephone": user.telephone}
    base.update(one(db, "SELECT telephone_verifie, telephone_en_attente FROM utilisateur WHERE id_utilisateur=:u", u=user.id))
    if user.is_patient:
        p = one(db, "SELECT nom, prenom FROM patient WHERE id_patient=:u", u=user.id)
        base.update(profil_complet=p is not None, nom=p and p["nom"], prenom=p and p["prenom"])
    elif user.is_pro:
        p = one(db, "SELECT nom, prenom, categorie, valide FROM professionnel_sante WHERE id_professionnel=:u", u=user.id)
        base.update(p or {}, peut_prescrire=user.peut_prescrire)
    else:
        base.update(nom="Administrateur", prenom="")
    unread = one(db, "SELECT count(*) AS n FROM notification WHERE id_utilisateur=:u AND canal='IN_APP' AND NOT lue", u=user.id)
    base["notifications_non_lues"] = unread["n"]
    return base

