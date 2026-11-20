"""IAM-02 à IAM-06, PRO-03 : prédictions de risque et consentement IA du patient."""
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.audit import audit
from app.core.deps import DB, Patient, PatientOrPro, ensure_access
from app.core.errors import AppError, Forbidden
from app.db.session import all_, one, run
from app.services import ml

router = APIRouter(tags=["IA / prédictions"])


class ConsentIA(BaseModel):
    accorde: bool


@router.put("/patients/me/consentement-ia", summary="RG-16 Consentement du patient au traitement IA")
def consentement_ia(body: ConsentIA, db: DB, user: Patient):
    run(db, "UPDATE patient SET consentement_ia=:a, consentement_ia_le=now() WHERE id_patient=:p", a=body.accorde, p=user.id)
    audit(db, "CONSENTEMENT_IA_" + ("ACCORDE" if body.accorde else "RETIRE"), user_id=user.id, patient=user.id, ip=user.ip)
    return {"consentement_ia": body.accorde}


@router.get("/patients/{patient_id}/predictions", summary="Historique des prédictions et facteurs")
def historique(patient_id: str, db: DB, user: PatientOrPro, limite: int = 20):
    ensure_access(db, user, patient_id, "IA")
    rows = all_(db, """SELECT pr.*, m.version AS modele_version FROM prediction_risque pr JOIN modele_ml m USING (id_modele)
                       WHERE id_patient=:p ORDER BY calculee_le DESC LIMIT :l""", p=patient_id, l=min(limite, 100))
    c = one(db, "SELECT consentement_ia FROM patient WHERE id_patient=:p", p=patient_id)
    return {"avertissement": ml.AVERTISSEMENT, "consentement_ia": bool(c and c["consentement_ia"]), "items": rows}


@router.post("/patients/{patient_id}/predictions", status_code=201, summary="IAM-02 Calculer maintenant")
def calculer(patient_id: str, db: DB, user: PatientOrPro):
    ensure_access(db, user, patient_id, "IA")
    try:
        return ml.predire(db, patient_id, auteur=user.id, ip=user.ip)
    except PermissionError as e:
        raise Forbidden(str(e)) from None
    except ml.PasAssezDeDonnees as e:
        raise AppError(422, "NOT_ENOUGH_DATA", str(e)) from None
    except LookupError as e:
        raise AppError(503, "NO_MODEL", str(e)) from None
