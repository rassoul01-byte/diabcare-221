"""Dépendances FastAPI : utilisateur courant, RBAC, contrôle d'accès à 3 niveaux (rôle, suivi, consentement)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Connection

from app.core.audit import audit
from app.core.errors import AppError, Forbidden
from app.core.security import decode_access_token
from app.db.session import engine, get_db, one

bearer = HTTPBearer(auto_error=False)
DB = Annotated[Connection, Depends(get_db)]


@dataclass
class CurrentUser:
    id: str
    role: str
    email: str | None
    telephone: str | None
    categorie: str | None = None   # pour les professionnels
    valide: bool = False
    ip: str | None = None

    @property
    def is_patient(self) -> bool:
        return self.role == "PATIENT"

    @property
    def is_pro(self) -> bool:
        return self.role == "PROFESSIONNEL"

    @property
    def is_admin(self) -> bool:
        return self.role == "ADMIN"

    @property
    def peut_prescrire(self) -> bool:
        return self.is_pro and self.valide and self.categorie in ("MEDECIN", "ENDOCRINOLOGUE")


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else None)


def current_user(request: Request, db: DB, cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> CurrentUser:
    if not cred:
        raise AppError(401, "UNAUTHENTICATED", "Authentification requise")
    try:
        data = decode_access_token(cred.credentials)
    except jwt.ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "Session expirée") from None
    except jwt.InvalidTokenError:
        raise AppError(401, "UNAUTHENTICATED", "Jeton invalide") from None
    # Statut relu à chaque requête : une suspension est effective immédiatement (ADM-01)
    u = one(db, """SELECT u.id_utilisateur, u.role, u.statut, u.email, u.telephone, ps.categorie, COALESCE(ps.valide, false) AS valide
                   FROM utilisateur u LEFT JOIN professionnel_sante ps ON ps.id_professionnel = u.id_utilisateur
                   WHERE u.id_utilisateur = :id""", id=data["sub"])
    if not u or u["statut"] != "ACTIF":
        raise AppError(401, "UNAUTHENTICATED", "Compte inactif")
    return CurrentUser(str(u["id_utilisateur"]), u["role"], u["email"], u["telephone"], u["categorie"], u["valide"], client_ip(request))


User = Annotated[CurrentUser, Depends(current_user)]


def require(*roles: str):
    def dep(user: User) -> CurrentUser:
        if user.role not in roles:
            raise Forbidden("Action non autorisée pour votre rôle")
        if user.is_pro and not user.valide:
            raise Forbidden("Compte professionnel en attente de validation (AUT-07)")
        return user
    return dep


Patient = Annotated[CurrentUser, Depends(require("PATIENT"))]
Pro = Annotated[CurrentUser, Depends(require("PROFESSIONNEL"))]
Admin = Annotated[CurrentUser, Depends(require("ADMIN"))]
PatientOrPro = Annotated[CurrentUser, Depends(require("PATIENT", "PROFESSIONNEL"))]


def _audit_hors_transaction(action: str, **kw) -> None:
    """L'audit d'un refus doit survivre au rollback de la requête."""
    with engine.begin() as c:
        audit(c, action, **kw)


def has_access(db: Connection, pro_id: str, patient_id: str, portee: str) -> bool:
    return one(db, "SELECT 1 AS ok FROM v_acces_autorises WHERE id_professionnel=:pro AND id_patient=:pat AND portee=:p",
               pro=pro_id, pat=patient_id, p=portee) is not None


def has_active_suivi(db: Connection, pro_id: str, patient_id: str) -> bool:
    return one(db, "SELECT 1 AS ok FROM suivi_patient WHERE id_professionnel=:pro AND id_patient=:pat AND statut='ACTIF'",
               pro=pro_id, pat=patient_id) is not None


def ensure_access(db: Connection, user: CurrentUser, patient_id: str, portee: str, *, write: bool = False) -> None:
    """RG-03 / CON-04 : patient → ses propres données ; professionnel → suivi ACTIF + consentement de la portée.
    Toute lecture par un professionnel est journalisée ; tout refus est journalisé et renvoie 403."""
    if user.is_patient:
        if str(patient_id) != user.id:
            raise Forbidden("Vous ne pouvez accéder qu'à vos propres données")
        return
    if user.is_pro and user.valide and has_access(db, user.id, patient_id, portee):
        audit(db, "ECRITURE_DOSSIER" if write else "LECTURE_DOSSIER", user_id=user.id, entite="patient",
              id_entite=patient_id, patient=patient_id, details={"portee": portee}, ip=user.ip)
        return
    _audit_hors_transaction("ACCES_REFUSE", user_id=user.id, entite="patient", id_entite=patient_id,
                            patient=patient_id, details={"portee": portee, "role": user.role}, ip=user.ip)
    raise Forbidden(f"Accès refusé : suivi actif et consentement « {portee} » requis")
