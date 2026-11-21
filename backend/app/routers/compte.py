"""Sécurité du compte (tous rôles) : téléphone vérifié, sessions actives, justificatif professionnel (AUT-07)."""
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Request, UploadFile
from pydantic import BaseModel, Field

from app.core.audit import audit
from app.core.config import settings
from app.core.deps import DB, User
from app.core.errors import AppError, Conflict, Forbidden
from app.core.security import sha256
from app.db.session import all_, one, run

router = APIRouter(tags=["Mon compte"])
MAGIC = {b"%PDF": ("pdf", "application/pdf"), b"\x89PNG": ("png", "image/png"), b"\xff\xd8\xff": ("jpg", "image/jpeg")}


class TelephoneIn(BaseModel):
    telephone: str


class CodeIn(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


def upload_root() -> Path:
    p = Path(settings.upload_dir)
    if not p.is_absolute():
        p = Path(__file__).resolve().parents[2] / p
    p.mkdir(parents=True, exist_ok=True)
    return p


@router.post("/me/telephone", summary="Ajouter / changer son numéro (code SMS envoyé au nouveau numéro)")
def demander_telephone(body: TelephoneIn, db: DB, user: User):
    from app.routers.auth import _send_otp, normalize_phone
    try:
        tel = normalize_phone(body.telephone)
    except ValueError as e:
        raise AppError(422, "INVALID", str(e)) from None
    if one(db, "SELECT 1 AS x FROM utilisateur WHERE telephone=:t AND id_utilisateur<>:u", t=tel, u=user.id):
        raise Conflict("Ce numéro est déjà utilisé par un autre compte")
    run(db, "UPDATE utilisateur SET telephone_en_attente=:t WHERE id_utilisateur=:u", t=tel, u=user.id)
    code = _send_otp(db, {"id_utilisateur": user.id, "telephone": tel, "email": None}, "TELEPHONE")
    out = {"message": f"Un code a été envoyé au {tel}"}
    if settings.expose_otp and settings.env != "prod":
        out["dev_otp"] = code
    return out


@router.post("/me/telephone/verifier", summary="Valider le nouveau numéro")
def verifier_telephone(body: CodeIn, db: DB, user: User):
    from app.routers.auth import _check_otp
    u = one(db, "SELECT telephone, telephone_en_attente FROM utilisateur WHERE id_utilisateur=:u", u=user.id)
    if not u["telephone_en_attente"]:
        raise AppError(400, "OTP_INVALID", "Aucun numéro en attente de vérification")
    _check_otp(db, {"id_utilisateur": user.id}, "TELEPHONE", body.code)
    if one(db, "SELECT 1 AS x FROM utilisateur WHERE telephone=:t AND id_utilisateur<>:u", t=u["telephone_en_attente"], u=user.id):
        raise Conflict("Ce numéro est déjà utilisé par un autre compte")
    run(db, "UPDATE utilisateur SET telephone=telephone_en_attente, telephone_en_attente=NULL, telephone_verifie=true WHERE id_utilisateur=:u", u=user.id)
    audit(db, "TELEPHONE_VERIFIE", user_id=user.id, entite="utilisateur", id_entite=user.id,
          details={"ancien": u["telephone"], "nouveau": u["telephone_en_attente"]}, ip=user.ip)
    return {"telephone": u["telephone_en_attente"], "telephone_verifie": True}


@router.get("/auth/sessions", summary="Appareils connectés")
def sessions(request: Request, db: DB, user: User):
    cur = request.cookies.get("dc_refresh")
    rows = all_(db, """SELECT id_session, agent, adresse_ip::text AS ip, created_at, expire_le, jeton_hash FROM session_refresh
                       WHERE id_utilisateur=:u AND revoque_le IS NULL AND expire_le > now() ORDER BY created_at DESC""", u=user.id)
    h = sha256(cur) if cur else None
    for r in rows:
        r["courante"] = r.pop("jeton_hash") == h
    return rows


@router.post("/auth/sessions/revoquer", summary="Déconnecter tous les autres appareils")
def revoquer(request: Request, db: DB, user: User):
    cur = request.cookies.get("dc_refresh")
    n = run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_utilisateur=:u AND revoque_le IS NULL AND jeton_hash <> :h",
            u=user.id, h=sha256(cur) if cur else "")
    audit(db, "SESSIONS_REVOQUEES", user_id=user.id, details={"nombre": n}, ip=user.ip)
    return {"revoquees": n}


@router.post("/pro/justificatif", summary="AUT-07 Déposer son justificatif (PDF, JPG, PNG ≤ 4 Mo)")
async def deposer_justificatif(db: DB, user: User, fichier: UploadFile = File(...)):
    if not user.is_pro:
        raise Forbidden("Réservé aux professionnels")
    data = await fichier.read(settings.upload_max_mo * 1024 * 1024 + 1)
    if len(data) > settings.upload_max_mo * 1024 * 1024:
        raise AppError(413, "TOO_LARGE", f"Fichier trop volumineux (maximum {settings.upload_max_mo} Mo)")
    kind = next((v for k, v in MAGIC.items() if data.startswith(k)), None)  # type vérifié sur le contenu, pas sur le nom
    if not kind:
        raise AppError(415, "UNSUPPORTED", "Format accepté : PDF, JPG ou PNG")
    ancien = one(db, "SELECT justificatif_fichier FROM professionnel_sante WHERE id_professionnel=:u", u=user.id)
    nom = f"{uuid.uuid4().hex}.{kind[0]}"
    # stocké en base : fonctionne aussi sur les hébergements sans disque persistant
    run(db, """INSERT INTO justificatif_fichier (id_professionnel, contenu, taille) VALUES (:u, :c, :n)
               ON CONFLICT (id_professionnel) DO UPDATE SET contenu=EXCLUDED.contenu, taille=EXCLUDED.taille, cree_le=now()""",
        u=user.id, c=data, n=len(data))
    run(db, """UPDATE professionnel_sante SET justificatif_fichier=:f, justificatif_type=:t, justificatif_depose_le=now(), motif_refus=NULL
               WHERE id_professionnel=:u""", f=nom, t=kind[1], u=user.id)
    if ancien and ancien["justificatif_fichier"]:
        (upload_root() / ancien["justificatif_fichier"]).unlink(missing_ok=True)  # ancien stockage sur disque
    audit(db, "JUSTIFICATIF_DEPOSE", user_id=user.id, entite="professionnel_sante", id_entite=user.id,
          details={"type": kind[1], "taille": len(data)}, ip=user.ip)
    return {"message": "Justificatif reçu : un administrateur va vérifier votre compte.", "type": kind[1]}


@router.get("/pro/statut-validation", summary="Où en est la validation de mon compte")
def statut_validation(db: DB, user: User):
    if not user.is_pro:
        raise Forbidden()
    return one(db, """SELECT valide, valide_le, motif_refus, justificatif_depose_le, justificatif_type, numero_ordre
                      FROM professionnel_sante WHERE id_professionnel=:u""", u=user.id)
