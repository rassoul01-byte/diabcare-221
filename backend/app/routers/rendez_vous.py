"""RDV-01 à RDV-05, PRO-04."""
from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from app.core.audit import audit
from app.core.deps import DB, PatientOrPro, has_active_suivi
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.core.security import now
from app.db.session import all_, one, run
from app.services.notifications import notify

router = APIRouter(tags=["Rendez-vous"])


class RdvIn(BaseModel):
    id_patient: UUID | None = None
    id_professionnel: UUID | None = None
    debut: datetime
    fin: datetime
    motif: str | None = Field(default=None, max_length=255)
    lieu_ou_lien: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _c(self):
        if self.debut.tzinfo is None:
            raise ValueError("Les dates doivent inclure le fuseau horaire")
        if self.fin <= self.debut:
            raise ValueError("La fin doit être après le début")
        if self.fin - self.debut > timedelta(hours=4):
            raise ValueError("Un rendez-vous ne peut pas dépasser 4 heures")
        return self


class RdvAction(BaseModel):
    action: Literal["CONFIRMER", "MODIFIER", "ANNULER", "REALISE", "MANQUE"]
    debut: datetime | None = None
    fin: datetime | None = None
    motif: str | None = Field(default=None, max_length=255)
    lieu_ou_lien: str | None = Field(default=None, max_length=255)


RDV_SQL = """SELECT r.*, p.nom AS patient_nom, p.prenom AS patient_prenom, ps.nom AS pro_nom, ps.prenom AS pro_prenom,
             ps.categorie, ps.structure FROM rendez_vous r JOIN patient p USING (id_patient) JOIN professionnel_sante ps USING (id_professionnel)"""


def _chevauche(db, pro_id, debut, fin, exclure=None) -> bool:
    return one(db, """SELECT 1 AS x FROM rendez_vous WHERE id_professionnel=:s AND statut='CONFIRME' AND id_rdv IS DISTINCT FROM CAST(:e AS UUID)
                      AND tstzrange(debut, fin) && tstzrange(:d, :f)""", s=pro_id, d=debut, f=fin, e=exclure) is not None


@router.post("/rendez-vous", status_code=201, summary="RDV-01 Programmer")
def programmer(body: RdvIn, db: DB, user: PatientOrPro):
    if user.is_patient:
        if not body.id_professionnel:
            raise Invalid("Choisissez le professionnel", "id_professionnel")
        patient_id, pro_id, dest = user.id, str(body.id_professionnel), str(body.id_professionnel)
    else:
        if not body.id_patient:
            raise Invalid("Choisissez le patient", "id_patient")
        patient_id, pro_id, dest = str(body.id_patient), user.id, str(body.id_patient)
    if not has_active_suivi(db, pro_id, patient_id):
        raise Forbidden("Un suivi actif est requis pour programmer un rendez-vous")
    if body.debut < now():
        raise Invalid("Le rendez-vous doit être dans le futur")
    if _chevauche(db, pro_id, body.debut, body.fin):
        raise Conflict("Ce créneau chevauche un rendez-vous confirmé du professionnel (RG-13)")
    r = one(db, """INSERT INTO rendez_vous (id_patient, id_professionnel, propose_par, debut, fin, motif, lieu_ou_lien)
                   VALUES (:p, :s, :by, :d, :f, :m, :l) RETURNING id_rdv""",
            p=patient_id, s=pro_id, by=user.role, d=body.debut, f=body.fin, m=body.motif, l=body.lieu_ou_lien)
    notify(db, dest, "RDV", "Rendez-vous proposé", f"Le {body.debut.astimezone().strftime('%d/%m à %H:%M')} — {body.motif or 'consultation'}",
           lien="/pro/agenda" if user.is_patient else "/patient/rendez-vous")
    audit(db, "RDV_PROPOSE", user_id=user.id, entite="rendez_vous", id_entite=r["id_rdv"], patient=patient_id, ip=user.ip)
    return one(db, RDV_SQL + " WHERE r.id_rdv=:i", i=r["id_rdv"])


@router.get("/rendez-vous", summary="RDV-05 Consulter (liste / calendrier)")
def lister(db: DB, user: PatientOrPro, debut: date | None = None, fin: date | None = None, statut: str | None = None):
    col = "r.id_patient" if user.is_patient else "r.id_professionnel"
    return all_(db, RDV_SQL + f""" WHERE {col}=:u AND (CAST(:d AS DATE) IS NULL OR r.debut >= CAST(:d AS DATE))
        AND (CAST(:f AS DATE) IS NULL OR r.debut < CAST(:f AS DATE) + 1)
        AND (CAST(:st AS TEXT) IS NULL OR r.statut::text = ANY(string_to_array(CAST(:st AS TEXT), ',')))
        ORDER BY r.debut""", u=user.id, d=debut, f=fin, st=statut)


@router.patch("/rendez-vous/{rdv_id}", summary="RDV-02 à RDV-04 Confirmer, modifier, annuler")
def agir(rdv_id: str, body: RdvAction, db: DB, user: PatientOrPro):
    r = one(db, "SELECT * FROM rendez_vous WHERE id_rdv=:i FOR UPDATE", i=rdv_id)
    mine = r and (str(r["id_patient"]) == user.id if user.is_patient else str(r["id_professionnel"]) == user.id)
    if not mine:
        raise NotFound("Rendez-vous")
    autre = str(r["id_professionnel"] if user.is_patient else r["id_patient"])
    lien = "/pro/agenda" if user.is_patient else "/patient/rendez-vous"
    if body.action == "CONFIRMER":
        if r["statut"] != "PROPOSE":
            raise Conflict("Seul un rendez-vous proposé peut être confirmé")
        if r["propose_par"] == user.role:
            raise Forbidden("La confirmation revient à l'autre partie")
        if r["debut"] < now():
            raise Conflict("Ce rendez-vous est déjà passé")
        if _chevauche(db, r["id_professionnel"], r["debut"], r["fin"], rdv_id):
            raise Conflict("Ce créneau chevauche un autre rendez-vous confirmé (RG-13)")
        run(db, "UPDATE rendez_vous SET statut='CONFIRME' WHERE id_rdv=:i", i=rdv_id)  # trigger : garde-fou concurrent
        notify(db, autre, "RDV", "Rendez-vous confirmé", r["debut"].strftime("%d/%m/%Y %H:%M"), lien=lien)
    elif body.action == "MODIFIER":
        if r["statut"] not in ("PROPOSE", "CONFIRME"):
            raise Conflict("Rendez-vous non modifiable")
        debut, fin = body.debut or r["debut"], body.fin or r["fin"]
        RdvIn(debut=debut, fin=fin)  # mêmes contrôles
        if debut < now():
            raise Invalid("Le rendez-vous doit être dans le futur")
        run(db, """UPDATE rendez_vous SET debut=:d, fin=:f, motif=COALESCE(:m, motif), lieu_ou_lien=COALESCE(:l, lieu_ou_lien),
                   statut='PROPOSE', propose_par=:by, rappel_24h_le=NULL, rappel_2h_le=NULL WHERE id_rdv=:i""",
            d=debut, f=fin, m=body.motif, l=body.lieu_ou_lien, by=user.role, i=rdv_id)
        notify(db, autre, "RDV", "Rendez-vous modifié — à confirmer", debut.strftime("%d/%m/%Y %H:%M"), lien=lien)
    elif body.action == "ANNULER":
        if r["statut"] in ("ANNULE", "REALISE", "MANQUE") or r["debut"] < now():
            raise Conflict("Seul un rendez-vous futur peut être annulé")
        run(db, "UPDATE rendez_vous SET statut='ANNULE' WHERE id_rdv=:i", i=rdv_id)
        notify(db, autre, "RDV", "Rendez-vous annulé", r["debut"].strftime("%d/%m/%Y %H:%M"), lien=lien)
    else:
        if not user.is_pro:
            raise Forbidden("Réservé au professionnel")
        if r["statut"] != "CONFIRME" or r["debut"] > now():
            raise Conflict("Seul un rendez-vous confirmé et passé peut être clôturé")
        run(db, "UPDATE rendez_vous SET statut=CAST(:s AS statut_rdv) WHERE id_rdv=:i", s=body.action, i=rdv_id)
    audit(db, f"RDV_{body.action}", user_id=user.id, entite="rendez_vous", id_entite=rdv_id, patient=r["id_patient"], ip=user.ip)
    return one(db, RDV_SQL + " WHERE r.id_rdv=:i", i=rdv_id)
