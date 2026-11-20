"""PAT-01 à PAT-03, HBA-03, NOT-05 : profil patient, objectifs, profil pro, préférences."""
from __future__ import annotations

from datetime import date, time
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.audit import audit
from app.core.deps import DB, Patient, PatientOrPro, User, ensure_access, has_active_suivi
from app.core.errors import Forbidden, Invalid, NotFound
from app.db.session import all_, one, run

router = APIRouter(tags=["Profils"])


class PatientProfil(BaseModel):
    nom: str = Field(min_length=1, max_length=100)
    prenom: str = Field(min_length=1, max_length=100)
    date_naissance: date
    sexe: Literal["F", "M"]
    type_diabete: Literal["TYPE_1", "TYPE_2", "GESTATIONNEL", "AUTRE"]
    date_diagnostic: date | None = None
    taille_cm: float | None = Field(default=None, ge=50, le=250)
    region: str | None = Field(default=None, max_length=100)
    contact_urgence_nom: str | None = Field(default=None, max_length=150)
    contact_urgence_tel: str | None = Field(default=None, max_length=30)
    sous_insuline: bool = False

    @field_validator("date_naissance")
    @classmethod
    def _naissance(cls, v: date):
        if v >= date.today():
            raise ValueError("La date de naissance doit être dans le passé")
        if v.year < 1900:
            raise ValueError("Date de naissance invalide")
        return v

    @model_validator(mode="after")
    def _diag(self):
        if self.date_diagnostic and (self.date_diagnostic > date.today() or self.date_diagnostic < self.date_naissance):
            raise ValueError("La date de diagnostic doit être entre la naissance et aujourd'hui")
        return self


class Objectifs(BaseModel):
    glycemie_cible_min: float = Field(ge=0.40, le=2.00)
    glycemie_cible_max: float = Field(ge=0.80, le=3.00)
    hba1c_objectif: float | None = Field(default=None, ge=4, le=12)
    verrouiller: bool = False

    @model_validator(mode="after")
    def _c(self):
        if self.glycemie_cible_min >= self.glycemie_cible_max:
            raise ValueError("La cible minimale doit être inférieure à la cible maximale")
        return self


class Preferences(BaseModel):
    canal_in_app: bool = True
    canal_sms: bool = True
    canal_email: bool = True
    canal_push: bool = False
    silence_debut: time | None = None
    silence_fin: time | None = None
    rappels_mesure: bool = True
    creneaux_mesure: list[time] = Field(default_factory=lambda: [time(7, 30)], max_length=8)
    rappels_traitement: bool = True
    langue: Literal["fr", "wo"] = "fr"
    economie_donnees: bool = False


PATIENT_COLS = """p.id_patient, p.nom, p.prenom, p.date_naissance, p.sexe, p.type_diabete, p.date_diagnostic, p.taille_cm,
    p.region, p.contact_urgence_nom, p.contact_urgence_tel, p.glycemie_cible_min, p.glycemie_cible_max, p.hba1c_objectif,
    p.sous_insuline, p.cibles_verrouillees_par, u.email, u.telephone,
    date_part('year', age(p.date_naissance))::int AS age"""


@router.get("/patients/me", summary="PAT-02 Mon profil")
def mon_profil(db: DB, user: Patient):
    p = one(db, f"SELECT {PATIENT_COLS} FROM patient p JOIN utilisateur u ON u.id_utilisateur=p.id_patient WHERE p.id_patient=:u", u=user.id)
    if not p:
        raise NotFound("Profil")
    return p


@router.put("/patients/me", summary="PAT-01 Créer / modifier le profil")
def maj_profil(body: PatientProfil, db: DB, user: Patient):
    avant = one(db, "SELECT * FROM patient WHERE id_patient=:u", u=user.id)
    d = body.model_dump()
    if avant:
        run(db, """UPDATE patient SET nom=:nom, prenom=:prenom, date_naissance=:date_naissance, sexe=:sexe, type_diabete=:type_diabete,
                   date_diagnostic=:date_diagnostic, taille_cm=:taille_cm, region=:region, contact_urgence_nom=:contact_urgence_nom,
                   contact_urgence_tel=:contact_urgence_tel, sous_insuline=:sous_insuline WHERE id_patient=:id""", **d, id=user.id)
    else:
        run(db, """INSERT INTO patient (id_patient, nom, prenom, date_naissance, sexe, type_diabete, date_diagnostic, taille_cm, region,
                   contact_urgence_nom, contact_urgence_tel, sous_insuline) VALUES (:id, :nom, :prenom, :date_naissance, :sexe, :type_diabete,
                   :date_diagnostic, :taille_cm, :region, :contact_urgence_nom, :contact_urgence_tel, :sous_insuline)""", **d, id=user.id)
    audit(db, "MODIFICATION_PROFIL" if avant else "CREATION_PROFIL", user_id=user.id, entite="patient", id_entite=user.id,
          patient=user.id, details={"avant": avant, "apres": d}, ip=user.ip)
    return mon_profil(db, user)


@router.get("/patients/{patient_id}", summary="Profil d'un patient (professionnel autorisé)")
def profil_patient(patient_id: str, db: DB, user: PatientOrPro):
    if user.is_pro:
        if not has_active_suivi(db, user.id, patient_id):
            ensure_access(db, user, patient_id, "GLYCEMIE")  # journalise le refus
        audit(db, "LECTURE_DOSSIER", user_id=user.id, entite="patient", id_entite=patient_id, patient=patient_id,
              details={"portee": "PROFIL"}, ip=user.ip)
    elif patient_id != user.id:
        raise Forbidden()
    p = one(db, f"SELECT {PATIENT_COLS} FROM patient p JOIN utilisateur u ON u.id_utilisateur=p.id_patient WHERE p.id_patient=:u", u=patient_id)
    if not p:
        raise NotFound("Patient")
    if user.is_pro:
        p.pop("email", None)  # minimisation : le pro n'a pas besoin de l'e-mail du patient
    return p


@router.put("/patients/{patient_id}/objectifs", summary="PAT-03 / HBA-03 Objectifs personnalisés")
def objectifs(patient_id: str, body: Objectifs, db: DB, user: PatientOrPro):
    p = one(db, "SELECT * FROM patient WHERE id_patient=:p", p=patient_id)
    if not p:
        raise NotFound("Patient")
    if user.is_patient:
        if patient_id != user.id:
            raise Forbidden()
        if p["cibles_verrouillees_par"]:
            raise Forbidden("Vos objectifs ont été fixés par votre médecin : contactez-le pour les modifier")
        if body.hba1c_objectif is not None and float(body.hba1c_objectif) != float(p["hba1c_objectif"]):
            raise Forbidden("L'objectif d'HbA1c est défini par votre médecin (HBA-03)")
        verrou = None
    else:
        if not has_active_suivi(db, user.id, patient_id):
            raise Forbidden("Suivi actif requis")
        if body.verrouiller and not user.peut_prescrire:
            raise Forbidden("Seul un médecin ou endocrinologue peut verrouiller les objectifs")
        if body.hba1c_objectif is not None and not user.peut_prescrire:
            raise Forbidden("Seul un médecin ou endocrinologue peut définir l'objectif d'HbA1c")
        verrou = user.id if body.verrouiller else p["cibles_verrouillees_par"]
    run(db, """UPDATE patient SET glycemie_cible_min=:mi, glycemie_cible_max=:ma, hba1c_objectif=COALESCE(:h, hba1c_objectif),
               cibles_verrouillees_par=:v WHERE id_patient=:p""",
        mi=body.glycemie_cible_min, ma=body.glycemie_cible_max, h=body.hba1c_objectif, v=verrou, p=patient_id)
    audit(db, "MODIFICATION_OBJECTIFS", user_id=user.id, entite="patient", id_entite=patient_id, patient=patient_id,
          details={"avant": {k: p[k] for k in ("glycemie_cible_min", "glycemie_cible_max", "hba1c_objectif")}, "apres": body.model_dump()}, ip=user.ip)
    return one(db, "SELECT glycemie_cible_min, glycemie_cible_max, hba1c_objectif, cibles_verrouillees_par FROM patient WHERE id_patient=:p", p=patient_id)


# ---------------------------------------------------------------- professionnel
@router.get("/pro/me", summary="Profil professionnel")
def pro_me(db: DB, user: User):
    if not user.is_pro:
        raise Forbidden()
    return one(db, """SELECT ps.*, u.email, u.telephone FROM professionnel_sante ps JOIN utilisateur u ON u.id_utilisateur=ps.id_professionnel
                      WHERE id_professionnel=:u""", u=user.id)


@router.get("/professionnels", summary="Annuaire des professionnels validés (pour demander un suivi)")
def annuaire(db: DB, user: User, q: str | None = None, categorie: str | None = None):
    return all_(db, """SELECT ps.id_professionnel, ps.nom, ps.prenom, ps.categorie, ps.specialite, ps.structure
                       FROM professionnel_sante ps JOIN utilisateur u ON u.id_utilisateur = ps.id_professionnel
                       WHERE ps.valide AND u.statut='ACTIF'
                         AND (CAST(:q AS TEXT) IS NULL OR (ps.nom || ' ' || ps.prenom || ' ' || coalesce(ps.structure,'')) ILIKE '%' || CAST(:q AS TEXT) || '%')
                         AND (CAST(:c AS TEXT) IS NULL OR ps.categorie::text = CAST(:c AS TEXT))
                       ORDER BY ps.nom LIMIT 50""", q=q, c=categorie)


# ---------------------------------------------------------------- préférences
@router.get("/me/preferences", summary="NOT-05 Préférences de notification")
def get_prefs(db: DB, user: User):
    p = one(db, "SELECT * FROM preference_notification WHERE id_utilisateur=:u", u=user.id)
    if not p:
        run(db, "INSERT INTO preference_notification (id_utilisateur) VALUES (:u)", u=user.id)
        p = one(db, "SELECT * FROM preference_notification WHERE id_utilisateur=:u", u=user.id)
    return p


@router.put("/me/preferences", summary="NOT-05 Modifier les préférences")
def put_prefs(body: Preferences, db: DB, user: User):
    if (body.silence_debut is None) != (body.silence_fin is None):
        raise Invalid("Indiquez le début et la fin de la plage silencieuse")
    get_prefs(db, user)
    d = body.model_dump()
    run(db, """UPDATE preference_notification SET canal_in_app=:canal_in_app, canal_sms=:canal_sms, canal_email=:canal_email,
               canal_push=:canal_push, silence_debut=:silence_debut, silence_fin=:silence_fin, rappels_mesure=:rappels_mesure,
               creneaux_mesure=:creneaux_mesure, rappels_traitement=:rappels_traitement, langue=:langue,
               economie_donnees=:economie_donnees WHERE id_utilisateur=:u""", **d, u=user.id)
    return get_prefs(db, user)
