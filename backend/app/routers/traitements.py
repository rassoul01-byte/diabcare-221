"""PRE-01 à PRE-05, TRT-01 à TRT-04, notes de suivi (RG-21)."""
from datetime import date, datetime, time, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, model_validator

from app.core.audit import audit
from app.core.deps import DB, Patient, PatientOrPro, Pro, ensure_access, has_active_suivi
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.core.security import now
from app.db.session import all_, one, run
from app.services import alertes as eng
from app.services.notifications import notify
from app.services.traitements import generer_prises, snapshot, supprimer_prises_futures

router = APIRouter(tags=["Traitements et prescriptions"])


class LigneIn(BaseModel):
    id_ligne: UUID | None = None   # fourni lors d'une modification pour conserver la ligne
    id_medicament: UUID
    posologie: str = Field(min_length=1, max_length=200)
    dose_unites: float | None = Field(default=None, gt=0, le=1000)
    frequence_par_jour: int = Field(ge=1, le=12)
    horaires: list[time]
    instructions: str | None = Field(default=None, max_length=1000)
    duree_jours: int | None = Field(default=None, gt=0, le=3650)

    @model_validator(mode="after")
    def _h(self):
        if len(self.horaires) != self.frequence_par_jour:
            raise ValueError("Le nombre d'horaires doit correspondre à la fréquence quotidienne")
        if len(set(self.horaires)) != len(self.horaires):
            raise ValueError("Horaires en double")
        self.horaires = sorted(self.horaires)
        return self


class PrescriptionIn(BaseModel):
    date_debut: date
    date_fin: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    lignes: list[LigneIn] = Field(min_length=1)  # RG-10

    @model_validator(mode="after")
    def _d(self):
        if self.date_fin and self.date_fin < self.date_debut:
            raise ValueError("La date de fin doit être postérieure ou égale à la date de début (RG-10)")
        return self


class RenewIn(BaseModel):
    date_debut: date | None = None
    date_fin: date | None = None


class DeclarationIn(BaseModel):
    statut: Literal["PRISE", "OUBLIEE", "RETARDEE"]
    declaree_le: datetime | None = None


class NoteIn(BaseModel):
    contenu: str = Field(min_length=2, max_length=4000)
    visible_patient: bool = True


def _detail(db, id_prescription) -> dict:
    pr = one(db, """SELECT pr.*, ps.nom AS pro_nom, ps.prenom AS pro_prenom, ps.categorie FROM prescription pr
                    JOIN professionnel_sante ps USING (id_professionnel) WHERE id_prescription=:p""", p=id_prescription)
    if not pr:
        raise NotFound("Prescription")
    pr["lignes"] = all_(db, """SELECT lp.*, m.nom_commercial, m.dci, m.forme, m.dosage, m.est_insuline, m.type_insuline
                               FROM ligne_prescription lp JOIN medicament m USING (id_medicament)
                               WHERE id_prescription=:p AND lp.active ORDER BY m.nom_commercial""", p=id_prescription)
    return pr


def _check_meds(db, lignes: list[LigneIn]) -> None:
    for lg in lignes:
        m = one(db, "SELECT actif, est_insuline FROM medicament WHERE id_medicament=:m", m=lg.id_medicament)
        if not m or not m["actif"]:
            raise Invalid("Médicament inconnu ou désactivé", "id_medicament")
        if m["est_insuline"] and not lg.dose_unites:
            raise Invalid("La dose en unités est obligatoire pour une insuline (INS-03)", "dose_unites")


def _insert_lignes(db, id_prescription, lignes: list[LigneIn]) -> None:
    for lg in lignes:
        run(db, """INSERT INTO ligne_prescription (id_prescription, id_medicament, posologie, dose_unites, frequence_par_jour, horaires,
                   instructions, duree_jours) VALUES (:p, :m, :po, :d, :f, :h, :i, :du)""",
            p=id_prescription, m=lg.id_medicament, po=lg.posologie, d=lg.dose_unites, f=lg.frequence_par_jour,
            h=lg.horaires, i=lg.instructions, du=lg.duree_jours)


def _own(db, user, id_prescription) -> dict:
    pr = one(db, "SELECT * FROM prescription WHERE id_prescription=:p FOR UPDATE", p=id_prescription)
    if not pr:
        raise NotFound("Prescription")
    if str(pr["id_professionnel"]) != user.id:
        raise Forbidden("Seul le prescripteur peut agir sur cette prescription")
    return pr


@router.get("/medicaments", summary="Catalogue des médicaments actifs")
def medicaments(db: DB, user: PatientOrPro, q: str | None = None):
    return all_(db, """SELECT * FROM medicament WHERE actif AND (CAST(:q AS TEXT) IS NULL OR (nom_commercial || ' ' || dci) ILIKE '%' || CAST(:q AS TEXT) || '%')
                       ORDER BY nom_commercial, dosage LIMIT 100""", q=q)


@router.post("/patients/{patient_id}/prescriptions", status_code=201, summary="PRE-01 Créer une prescription")
def creer(patient_id: str, body: PrescriptionIn, db: DB, user: Pro):
    if not user.peut_prescrire:
        raise Forbidden("Seuls les médecins et endocrinologues validés peuvent prescrire (RG-21)")
    if not has_active_suivi(db, user.id, patient_id):
        raise Forbidden("Un suivi actif est requis pour prescrire (RG-09)")
    _check_meds(db, body.lignes)
    pr = one(db, """INSERT INTO prescription (id_patient, id_professionnel, date_debut, date_fin, notes)
                    VALUES (:p, :s, :d, :f, :n) RETURNING id_prescription""",  # le trigger vérifie à nouveau (défense en profondeur)
             p=patient_id, s=user.id, d=body.date_debut, f=body.date_fin, n=body.notes)
    _insert_lignes(db, pr["id_prescription"], body.lignes)
    snapshot(db, pr["id_prescription"], user.id)
    generer_prises(db, pr["id_prescription"])
    if any(one(db, "SELECT est_insuline FROM medicament WHERE id_medicament=:m", m=lg.id_medicament)["est_insuline"] for lg in body.lignes):
        run(db, "UPDATE patient SET sous_insuline=true WHERE id_patient=:p", p=patient_id)
    notify(db, patient_id, "PRESCRIPTION", "Nouvelle prescription", "Votre médecin a ajouté un traitement.", lien="/patient/traitements")
    audit(db, "PRESCRIPTION_CREATION", user_id=user.id, entite="prescription", id_entite=pr["id_prescription"], patient=patient_id,
          details=body.model_dump(mode="json"), ip=user.ip)
    return _detail(db, pr["id_prescription"])


@router.get("/patients/{patient_id}/prescriptions", summary="PRE-02 Consulter les prescriptions")
def lister(patient_id: str, db: DB, user: PatientOrPro, statut: str | None = None):
    if user.is_patient:
        ensure_access(db, user, patient_id, "TRAITEMENTS")
        cond = ""
    else:
        if not has_active_suivi(db, user.id, patient_id):
            ensure_access(db, user, patient_id, "TRAITEMENTS")
        cond = "AND pr.id_professionnel = CAST(:u AS UUID)"   # PRE-02 : le pro voit celles qu'il a émises
    ids = all_(db, f"""SELECT id_prescription FROM prescription pr WHERE id_patient=:p {cond}
                       AND (CAST(:st AS TEXT) IS NULL OR statut::text = CAST(:st AS TEXT)) ORDER BY created_at DESC""",
               p=patient_id, u=user.id, st=statut)
    return [_detail(db, r["id_prescription"]) for r in ids]


@router.get("/prescriptions/{prescription_id}/versions", summary="PRE-03 Historique des versions")
def versions(prescription_id: str, db: DB, user: PatientOrPro):
    pr = one(db, "SELECT id_patient, id_professionnel FROM prescription WHERE id_prescription=:p", p=prescription_id)
    if not pr:
        raise NotFound("Prescription")
    if user.is_pro and str(pr["id_professionnel"]) != user.id:
        ensure_access(db, user, str(pr["id_patient"]), "TRAITEMENTS")
    elif user.is_patient and str(pr["id_patient"]) != user.id:
        raise Forbidden()
    return all_(db, "SELECT version, contenu, auteur, cree_le FROM prescription_version WHERE id_prescription=:p ORDER BY version DESC", p=prescription_id)


@router.put("/prescriptions/{prescription_id}", summary="PRE-03 Modifier (versionnée)")
def modifier(prescription_id: str, body: PrescriptionIn, db: DB, user: Pro):
    pr = _own(db, user, prescription_id)
    if pr["statut"] != "ACTIVE":
        raise Conflict("Seule une prescription active peut être modifiée")
    _check_meds(db, body.lignes)
    existantes = {str(r["id_ligne"]) for r in all_(db, "SELECT id_ligne FROM ligne_prescription WHERE id_prescription=:p AND active", p=prescription_id)}
    gardees = {str(lg.id_ligne) for lg in body.lignes if lg.id_ligne}
    if not gardees <= existantes:
        raise Invalid("Ligne inconnue", "id_ligne")
    for lid in existantes - gardees:   # [R38] ligne retirée : désactivée, prises futures supprimées
        run(db, "UPDATE ligne_prescription SET active=false WHERE id_ligne=:l", l=lid)
        supprimer_prises_futures(db, id_ligne=lid)
    for lg in body.lignes:
        if lg.id_ligne:
            run(db, """UPDATE ligne_prescription SET id_medicament=:m, posologie=:po, dose_unites=:d, frequence_par_jour=:f, horaires=:h,
                       instructions=:i, duree_jours=:du WHERE id_ligne=:l""", m=lg.id_medicament, po=lg.posologie, d=lg.dose_unites,
                f=lg.frequence_par_jour, h=lg.horaires, i=lg.instructions, du=lg.duree_jours, l=lg.id_ligne)
            supprimer_prises_futures(db, id_ligne=lg.id_ligne)  # horaires éventuellement changés : on régénère
    _insert_lignes(db, prescription_id, [lg for lg in body.lignes if not lg.id_ligne])
    run(db, "UPDATE prescription SET date_debut=:d, date_fin=:f, notes=:n, version=version+1 WHERE id_prescription=:p",
        d=body.date_debut, f=body.date_fin, n=body.notes, p=prescription_id)
    snapshot(db, prescription_id, user.id)
    generer_prises(db, prescription_id)
    notify(db, pr["id_patient"], "PRESCRIPTION", "Traitement modifié", "Votre médecin a modifié votre traitement.", lien="/patient/traitements")
    audit(db, "PRESCRIPTION_MODIFICATION", user_id=user.id, entite="prescription", id_entite=prescription_id, patient=pr["id_patient"],
          details={"apres": body.model_dump(mode="json")}, ip=user.ip)
    return _detail(db, prescription_id)


@router.post("/prescriptions/{prescription_id}/renew", status_code=201, summary="PRE-04 Renouveler")
def renouveler(prescription_id: str, body: RenewIn, db: DB, user: Pro):
    pr = _own(db, user, prescription_id)
    if pr["statut"] not in ("ACTIVE", "CLOTUREE"):
        raise Conflict("Prescription non renouvelable")
    debut = body.date_debut or max(date.today(), (pr["date_fin"] or date.today()) + timedelta(days=0))
    duree = (pr["date_fin"] - pr["date_debut"]).days if pr["date_fin"] else None
    fin = body.date_fin or (debut + timedelta(days=duree) if duree is not None else None)
    if fin and fin < debut:
        raise Invalid("La date de fin doit être postérieure ou égale à la date de début")
    new = one(db, """INSERT INTO prescription (id_patient, id_professionnel, id_prescription_precedente, date_debut, date_fin, notes)
                     VALUES (:p, :s, :old, :d, :f, :n) RETURNING id_prescription""",
              p=pr["id_patient"], s=user.id, old=prescription_id, d=debut, f=fin, n=pr["notes"])
    run(db, """INSERT INTO ligne_prescription (id_prescription, id_medicament, posologie, dose_unites, frequence_par_jour, horaires, instructions, duree_jours)
               SELECT :n, id_medicament, posologie, dose_unites, frequence_par_jour, horaires, instructions, duree_jours
               FROM ligne_prescription WHERE id_prescription=:o AND active""", n=new["id_prescription"], o=prescription_id)
    if pr["statut"] == "ACTIVE":
        run(db, "UPDATE prescription SET statut='CLOTUREE' WHERE id_prescription=:p", p=prescription_id)
        supprimer_prises_futures(db, id_prescription=prescription_id)
    snapshot(db, new["id_prescription"], user.id)
    generer_prises(db, new["id_prescription"])
    notify(db, pr["id_patient"], "PRESCRIPTION", "Traitement renouvelé", "", lien="/patient/traitements")
    audit(db, "PRESCRIPTION_RENOUVELLEMENT", user_id=user.id, entite="prescription", id_entite=new["id_prescription"],
          patient=pr["id_patient"], details={"precedente": prescription_id}, ip=user.ip)
    return _detail(db, new["id_prescription"])


@router.post("/prescriptions/{prescription_id}/close", summary="PRE-05 Clôturer")
def cloturer(prescription_id: str, db: DB, user: Pro):
    pr = _own(db, user, prescription_id)
    if pr["statut"] != "ACTIVE":
        raise Conflict("Prescription déjà clôturée")
    run(db, "UPDATE prescription SET statut='CLOTUREE', date_fin = LEAST(COALESCE(date_fin, CURRENT_DATE), CURRENT_DATE) WHERE id_prescription=:p",
        p=prescription_id)
    supprimees = supprimer_prises_futures(db, id_prescription=prescription_id)
    notify(db, pr["id_patient"], "PRESCRIPTION", "Traitement arrêté", "Un traitement a été clôturé par votre médecin.", lien="/patient/traitements")
    audit(db, "PRESCRIPTION_CLOTURE", user_id=user.id, entite="prescription", id_entite=prescription_id, patient=pr["id_patient"],
          details={"prises_futures_supprimees": supprimees}, ip=user.ip)
    return _detail(db, prescription_id)


# ---------------------------------------------------------------- traitements / prises
@router.get("/patients/{patient_id}/traitements", summary="TRT-01 Traitements en cours et prises prévues")
def traitements(patient_id: str, db: DB, user: PatientOrPro, jour: date | None = None):
    ensure_access(db, user, patient_id, "TRAITEMENTS")
    ids = all_(db, "SELECT id_prescription FROM prescription WHERE id_patient=:p AND statut='ACTIVE' ORDER BY date_debut", p=patient_id)
    jour = jour or date.today()
    prises = all_(db, """SELECT pt.*, m.nom_commercial, m.dosage, lp.posologie, lp.dose_unites, m.est_insuline
                         FROM prise_traitement pt JOIN ligne_prescription lp USING (id_ligne) JOIN medicament m USING (id_medicament)
                         JOIN prescription pr USING (id_prescription)
                         WHERE pr.id_patient=:p AND pt.prevue_le >= CAST(:j AS date) AND pt.prevue_le < CAST(:j AS date) + 1
                         ORDER BY pt.prevue_le""", p=patient_id, j=jour)
    return {"prescriptions": [_detail(db, r["id_prescription"]) for r in ids], "prises_du_jour": prises,
            "observance": {"7j": eng.observance(db, patient_id, 7), "30j": eng.observance(db, patient_id, 30)}}


@router.get("/patients/{patient_id}/prises", summary="Historique des prises")
def prises(patient_id: str, db: DB, user: PatientOrPro, debut: date | None = None, fin: date | None = None):
    ensure_access(db, user, patient_id, "TRAITEMENTS")
    fin = fin or date.today() + timedelta(days=1)
    debut = debut or fin - timedelta(days=14)
    return all_(db, """SELECT pt.*, m.nom_commercial, m.dosage, lp.posologie FROM prise_traitement pt
                       JOIN ligne_prescription lp USING (id_ligne) JOIN medicament m USING (id_medicament) JOIN prescription pr USING (id_prescription)
                       WHERE pr.id_patient=:p AND pt.prevue_le >= :d AND pt.prevue_le < CAST(:f AS date) + 1 ORDER BY pt.prevue_le DESC""",
                p=patient_id, d=debut, f=fin)


@router.post("/prises/{prise_id}/declaration", summary="TRT-02 / TRT-03 Déclarer prise, retard ou oubli")
def declarer(prise_id: str, body: DeclarationIn, db: DB, user: Patient):
    p = one(db, """SELECT pt.*, pr.id_patient FROM prise_traitement pt JOIN ligne_prescription lp USING (id_ligne)
                   JOIN prescription pr USING (id_prescription) WHERE pt.id_prise=:i FOR UPDATE OF pt""", i=prise_id)
    if not p or str(p["id_patient"]) != user.id:
        raise NotFound("Prise")
    if p["prevue_le"] > now() + timedelta(hours=2):
        raise Invalid("Cette prise est prévue plus tard : vous pourrez la déclarer à l'approche de l'heure")
    quand = body.declaree_le or now()
    if quand > now() + timedelta(minutes=5):
        raise Invalid("L'heure de prise ne peut pas être dans le futur")
    statut = body.statut
    if statut == "PRISE" and quand - p["prevue_le"] > timedelta(hours=2):
        statut = "RETARDEE"   # prise déclarée plus de 2 h après l'heure prévue
    run(db, "UPDATE prise_traitement SET statut=:s, declaree_le=:d, automatique=false WHERE id_prise=:i", s=statut, d=quand, i=prise_id)
    audit(db, "DECLARATION_PRISE", user_id=user.id, entite="prise_traitement", id_entite=prise_id, patient=user.id,
          details={"statut": statut, "avant": p["statut"]}, ip=user.ip)
    eng.evaluer_observance(db, user.id)
    return one(db, "SELECT * FROM prise_traitement WHERE id_prise=:i", i=prise_id)


@router.get("/patients/{patient_id}/observance", summary="TRT-04 Taux d'observance 7 / 30 jours")
def observance(patient_id: str, db: DB, user: PatientOrPro):
    ensure_access(db, user, patient_id, "TRAITEMENTS")
    statuts = [r["statut"] for r in all_(db, """SELECT pt.statut FROM prise_traitement pt JOIN ligne_prescription USING (id_ligne)
        JOIN prescription pr USING (id_prescription) WHERE pr.id_patient=:p AND pt.statut IS NOT NULL ORDER BY pt.prevue_le DESC LIMIT 50""", p=patient_id)]
    consecutifs = 0
    for s in statuts:
        if s != "OUBLIEE":
            break
        consecutifs += 1
    par_jour = all_(db, """SELECT pt.prevue_le::date AS jour, count(*) FILTER (WHERE pt.statut IN ('PRISE','RETARDEE')) AS effectuees,
                           count(*) AS prevues FROM prise_traitement pt JOIN ligne_prescription USING (id_ligne) JOIN prescription pr USING (id_prescription)
                           WHERE pr.id_patient=:p AND pt.statut IS NOT NULL AND pt.prevue_le >= now() - interval '30 days' GROUP BY 1 ORDER BY 1""", p=patient_id)
    return {"7j": eng.observance(db, patient_id, 7), "30j": eng.observance(db, patient_id, 30),
            "oublis_consecutifs": consecutifs, "objectif": 0.8, "par_jour": par_jour}


# ---------------------------------------------------------------- notes de suivi
@router.post("/patients/{patient_id}/notes", status_code=201, summary="Conseil / observation d'un professionnel (RG-21)")
def ajouter_note(patient_id: str, body: NoteIn, db: DB, user: Pro):
    if not has_active_suivi(db, user.id, patient_id):
        raise Forbidden("Un suivi actif est requis")
    n = one(db, """INSERT INTO note_suivi (id_patient, id_professionnel, contenu, visible_patient) VALUES (:p, :s, :c, :v) RETURNING *""",
            p=patient_id, s=user.id, c=body.contenu, v=body.visible_patient)
    if body.visible_patient:
        notify(db, patient_id, "NOTE", "Nouveau conseil de votre soignant", body.contenu[:140], lien="/patient")
    audit(db, "NOTE_SUIVI", user_id=user.id, entite="note_suivi", id_entite=n["id_note"], patient=patient_id, ip=user.ip)
    return n


@router.get("/patients/{patient_id}/notes", summary="Notes et conseils")
def notes(patient_id: str, db: DB, user: PatientOrPro):
    if user.is_patient:
        if patient_id != user.id:
            raise Forbidden()
        cond = "AND n.visible_patient"
    else:
        if not has_active_suivi(db, user.id, patient_id):
            raise Forbidden("Un suivi actif est requis")
        cond = "AND (n.visible_patient OR n.id_professionnel = CAST(:u AS UUID))"
    return all_(db, f"""SELECT n.*, ps.nom, ps.prenom, ps.categorie FROM note_suivi n JOIN professionnel_sante ps USING (id_professionnel)
                        WHERE n.id_patient=:p {cond} ORDER BY n.created_at DESC LIMIT 100""", p=patient_id, u=user.id)

