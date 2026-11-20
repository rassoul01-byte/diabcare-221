"""SUI-01 à SUI-04, CON-01 à CON-03, TRA-03."""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from app.core.audit import audit
from app.core.deps import DB, Patient, PatientOrPro
from app.core.errors import AppError, Conflict, Forbidden, Invalid, NotFound
from app.db.session import all_, one, run
from app.services.notifications import notify

router = APIRouter(tags=["Suivi et consentements"])
PORTEES = ["GLYCEMIE", "TENSION", "POIDS", "HBA1C", "INSULINE", "BILAN", "ALIMENTATION", "ACTIVITE", "TRAITEMENTS", "IA"]


class SuiviIn(BaseModel):
    id_professionnel: UUID | None = None      # demande par le patient
    identifiant_patient: str | None = None    # demande par le pro (e-mail ou téléphone du patient)
    message: str | None = Field(default=None, max_length=500)


class SuiviAction(BaseModel):
    action: Literal["ACCEPTER", "REFUSER", "TERMINER"]


class ConsentementsIn(BaseModel):
    id_professionnel: UUID
    portees: list[Literal["GLYCEMIE", "TENSION", "POIDS", "HBA1C", "INSULINE", "BILAN", "ALIMENTATION", "ACTIVITE", "TRAITEMENTS", "IA"]]

    @model_validator(mode="after")
    def _u(self):
        self.portees = sorted(set(self.portees))
        return self


SUIVI_SQL = """SELECT s.*, p.nom AS patient_nom, p.prenom AS patient_prenom, ps.nom AS pro_nom, ps.prenom AS pro_prenom,
               ps.categorie, ps.specialite, ps.structure
               FROM suivi_patient s JOIN patient p USING (id_patient) JOIN professionnel_sante ps USING (id_professionnel)"""


@router.post("/suivis", status_code=201, summary="SUI-01 Demander un suivi")
def demander(body: SuiviIn, db: DB, user: PatientOrPro):
    if user.is_patient:
        if not body.id_professionnel:
            raise Invalid("Choisissez un professionnel", "id_professionnel")
        if not one(db, "SELECT 1 AS x FROM patient WHERE id_patient=:p", p=user.id):
            raise Invalid("Complétez votre profil avant de demander un suivi")
        pro = one(db, """SELECT ps.id_professionnel FROM professionnel_sante ps JOIN utilisateur u ON u.id_utilisateur=ps.id_professionnel
                         WHERE ps.id_professionnel=:i AND ps.valide AND u.statut='ACTIF'""", i=body.id_professionnel)
        if not pro:
            raise NotFound("Professionnel validé")
        patient_id, pro_id, dest = user.id, str(body.id_professionnel), str(body.id_professionnel)
    else:
        if not body.identifiant_patient:
            raise Invalid("Indiquez l'e-mail ou le téléphone du patient", "identifiant_patient")
        from app.routers.auth import _find_user
        u = _find_user(db, body.identifiant_patient)
        if not u or u["role"] != "PATIENT" or u["statut"] != "ACTIF" or not one(db, "SELECT 1 AS x FROM patient WHERE id_patient=:p", p=u["id_utilisateur"]):
            raise NotFound("Patient actif")
        patient_id, pro_id, dest = str(u["id_utilisateur"]), user.id, str(u["id_utilisateur"])
    if one(db, "SELECT 1 AS x FROM suivi_patient WHERE id_patient=:p AND id_professionnel=:s AND statut IN ('EN_ATTENTE','ACTIF')", p=patient_id, s=pro_id):
        raise Conflict("Un suivi est déjà en cours ou en attente avec ce professionnel (RG-05)")
    s = one(db, """INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, message) VALUES (:p, :s, :i, :m)
                   RETURNING id_suivi""", p=patient_id, s=pro_id, i=user.role, m=body.message)
    notify(db, dest, "SUIVI_DEMANDE", "Nouvelle demande de suivi", body.message or "Une demande de suivi vous attend.",
           lien="/patient/soignants" if user.is_pro else "/pro/patients")
    audit(db, "DEMANDE_SUIVI", user_id=user.id, entite="suivi_patient", id_entite=s["id_suivi"], patient=patient_id, ip=user.ip)
    return one(db, SUIVI_SQL + " WHERE s.id_suivi=:i", i=s["id_suivi"])


@router.get("/suivis", summary="Mes suivis (demandes reçues, envoyées, actifs)")
def lister(db: DB, user: PatientOrPro, statut: str | None = None):
    col = "s.id_patient" if user.is_patient else "s.id_professionnel"
    rows = all_(db, SUIVI_SQL + f" WHERE {col}=:u AND (CAST(:st AS TEXT) IS NULL OR s.statut::text = CAST(:st AS TEXT)) ORDER BY s.updated_at DESC",
                u=user.id, st=statut)
    if user.is_patient:
        cons = all_(db, "SELECT id_professionnel, portee FROM consentement WHERE id_patient=:u AND date_retrait IS NULL", u=user.id)
        for r in rows:
            r["portees"] = sorted(c["portee"] for c in cons if c["id_professionnel"] == r["id_professionnel"])
    else:
        cons = all_(db, "SELECT id_patient, portee FROM v_acces_autorises WHERE id_professionnel=:u", u=user.id)
        for r in rows:
            r["portees"] = sorted(c["portee"] for c in cons if c["id_patient"] == r["id_patient"])
    for r in rows:
        r["recu"] = r["initiateur"] != user.role
    return rows


@router.patch("/suivis/{suivi_id}", summary="SUI-02 / SUI-04 Accepter, refuser, terminer")
def agir(suivi_id: str, body: SuiviAction, db: DB, user: PatientOrPro):
    s = one(db, "SELECT * FROM suivi_patient WHERE id_suivi=:i FOR UPDATE", i=suivi_id)
    mine = s and (str(s["id_patient"]) == user.id if user.is_patient else str(s["id_professionnel"]) == user.id)
    if not mine:
        raise NotFound("Suivi")
    autre = str(s["id_professionnel"] if user.is_patient else s["id_patient"])
    if body.action in ("ACCEPTER", "REFUSER"):
        if s["statut"] != "EN_ATTENTE":
            raise Conflict("Cette demande a déjà été traitée")
        if s["initiateur"] == user.role:
            raise Forbidden("Seule l'autre partie peut accepter ou refuser la demande")
        nouveau = "ACTIF" if body.action == "ACCEPTER" else "REFUSE"
        run(db, "UPDATE suivi_patient SET statut=CAST(:st AS statut_suivi), date_debut = CASE WHEN CAST(:st AS TEXT)='ACTIF' THEN CURRENT_DATE END WHERE id_suivi=:i",
            st=nouveau, i=suivi_id)
        titre = "Suivi accepté" if nouveau == "ACTIF" else "Suivi refusé"
        contenu = "Choisissez les données que vous partagez dans « Mes soignants »." if nouveau == "ACTIF" and user.is_pro else ""
        notify(db, autre, "SUIVI_REPONSE", titre, contenu, lien="/patient/soignants" if user.is_pro else "/pro/patients")
    else:
        if s["statut"] not in ("ACTIF", "EN_ATTENTE"):
            raise Conflict("Ce suivi est déjà terminé")
        if s["statut"] == "EN_ATTENTE" and s["initiateur"] != user.role:
            raise Invalid("Refusez la demande plutôt que de la terminer")
        nouveau = "TERMINE"
        # le trigger trg_suivi_fin retire les consentements en cours : l'accès cesse immédiatement
        run(db, "UPDATE suivi_patient SET statut='TERMINE', date_fin=CURRENT_DATE, date_debut=COALESCE(date_debut, CURRENT_DATE) WHERE id_suivi=:i", i=suivi_id)
        notify(db, autre, "SUIVI_FIN", "Fin de suivi", "Le suivi a été arrêté.")
    audit(db, f"SUIVI_{nouveau}", user_id=user.id, entite="suivi_patient", id_entite=suivi_id, patient=s["id_patient"], ip=user.ip)
    return one(db, SUIVI_SQL + " WHERE s.id_suivi=:i", i=suivi_id)


# ---------------------------------------------------------------- consentements
@router.get("/consentements", summary="CON-03 Mes consentements (en cours + historique)")
def consentements(db: DB, user: Patient):
    rows = all_(db, """SELECT c.*, ps.nom, ps.prenom, ps.categorie FROM consentement c JOIN professionnel_sante ps USING (id_professionnel)
                       WHERE c.id_patient=:u ORDER BY c.date_octroi DESC""", u=user.id)
    return {"en_cours": [r for r in rows if r["date_retrait"] is None], "historique": rows, "portees": PORTEES}


@router.put("/consentements", summary="CON-01 / CON-02 Définir les portées partagées avec un professionnel")
def definir(body: ConsentementsIn, db: DB, user: Patient):
    pro_id = str(body.id_professionnel)
    actuelles = {r["portee"] for r in all_(db, """SELECT portee FROM consentement WHERE id_patient=:p AND id_professionnel=:s
                                                   AND date_retrait IS NULL""", p=user.id, s=pro_id)}
    voulues = set(body.portees)
    a_ajouter, a_retirer = voulues - actuelles, actuelles - voulues
    if a_ajouter and not one(db, "SELECT 1 AS x FROM suivi_patient WHERE id_patient=:p AND id_professionnel=:s AND statut='ACTIF'", p=user.id, s=pro_id):
        raise AppError(403, "NO_ACTIVE_SUIVI", "Un suivi actif est requis pour partager des données (CON-01)")
    for po in sorted(a_retirer):
        run(db, """UPDATE consentement SET date_retrait=now(), motif_retrait='PATIENT' WHERE id_patient=:p AND id_professionnel=:s
                   AND portee=:po AND date_retrait IS NULL""", p=user.id, s=pro_id, po=po)
        audit(db, "CONSENTEMENT_RETIRE", user_id=user.id, entite="consentement", id_entite=None, patient=user.id,
              details={"professionnel": pro_id, "portee": po}, ip=user.ip)
    for po in sorted(a_ajouter):
        run(db, "INSERT INTO consentement (id_patient, id_professionnel, portee) VALUES (:p, :s, :po)", p=user.id, s=pro_id, po=po)
        audit(db, "CONSENTEMENT_ACCORDE", user_id=user.id, entite="consentement", patient=user.id,
              details={"professionnel": pro_id, "portee": po}, ip=user.ip)
    if a_ajouter or a_retirer:
        notify(db, pro_id, "CONSENTEMENT", "Partage de données mis à jour",
               f"Accès accordés : {', '.join(sorted(a_ajouter)) or '—'} ; retirés : {', '.join(sorted(a_retirer)) or '—'}")
    return {"portees": sorted(voulues), "ajoutees": sorted(a_ajouter), "retirees": sorted(a_retirer)}


@router.get("/me/acces", summary="TRA-03 Qui a consulté mes données")
def mes_acces(db: DB, user: Patient, limite: int = 100):
    return all_(db, """SELECT j.cree_le, j.action, j.details->>'portee' AS portee, j.adresse_ip::text AS ip,
                       coalesce(ps.prenom || ' ' || ps.nom, 'Administrateur') AS acteur, ps.categorie
                       FROM journal_audit j LEFT JOIN professionnel_sante ps ON ps.id_professionnel = j.id_utilisateur
                       WHERE j.id_patient_concerne=:u AND j.id_utilisateur IS DISTINCT FROM :u
                         AND j.action IN ('LECTURE_DOSSIER','ECRITURE_DOSSIER','ACCES_REFUSE','EXPORT_DOSSIER')
                       ORDER BY j.cree_le DESC LIMIT :l""", u=user.id, l=min(limite, 500))
