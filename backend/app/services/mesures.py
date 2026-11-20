"""Registre des types de mesures et logique d'enregistrement commune (saisie, hors-ligne, SMS)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import Connection

from app.core.audit import audit
from app.core.errors import Invalid
from app.core.security import now
from app.db.session import one
from app.services import alertes as eng

TOLERANCE = timedelta(minutes=5)  # dérive d'horloge tolérée pour « non future »


def _not_future_dt(v: datetime) -> datetime:
    if v.tzinfo is None:
        raise ValueError("La date doit inclure le fuseau horaire")
    if v > now() + TOLERANCE:
        raise ValueError("La date de mesure ne peut pas être dans le futur")
    if v < now() - timedelta(days=3650):
        raise ValueError("Date trop ancienne")
    return v


def _not_future_d(v: date) -> date:
    if v > date.today():
        raise ValueError("La date ne peut pas être dans le futur")
    return v


class _Base(BaseModel):
    id_client: UUID | None = None  # identifiant généré sur l'appareil (idempotence hors-ligne)


class GlycemieIn(_Base):
    valeur: float = Field(description="Valeur dans l'unité indiquée")
    unite: Literal["g/L", "mmol/L", "mg/dL"] = "g/L"
    contexte: Literal["A_JEUN", "AVANT_REPAS", "APRES_REPAS", "COUCHER", "NUIT", "AUTRE"] = "AUTRE"
    mesure_le: datetime
    commentaire: str | None = Field(default=None, max_length=500)
    _d = field_validator("mesure_le")(classmethod(lambda c, v: _not_future_dt(v)))

    @property
    def valeur_g_l(self) -> float:
        f = {"g/L": 1, "mmol/L": 0.18016, "mg/dL": 0.01}[self.unite]
        return round(self.valeur * f, 2)

    @model_validator(mode="after")
    def _bornes(self):
        if not 0.20 <= self.valeur_g_l <= 6.00:  # RG-06
            raise ValueError("La glycémie doit être comprise entre 0,20 et 6,00 g/L (1,1 à 33,3 mmol/L)")
        return self

    def to_db(self) -> dict:
        return {"valeur_g_l": self.valeur_g_l, "contexte": self.contexte, "mesure_le": self.mesure_le, "commentaire": self.commentaire}


class TensionIn(_Base):
    systolique: int = Field(ge=50, le=300)
    diastolique: int = Field(ge=30, le=200)
    frequence_cardiaque: int | None = Field(default=None, ge=30, le=250)
    mesure_le: datetime
    commentaire: str | None = Field(default=None, max_length=500)
    _d = field_validator("mesure_le")(classmethod(lambda c, v: _not_future_dt(v)))

    @model_validator(mode="after")
    def _sd(self):
        if self.systolique <= self.diastolique:  # RG-07
            raise ValueError("La systolique doit être supérieure à la diastolique")
        return self

    def to_db(self) -> dict:
        return self.model_dump(exclude={"id_client"})


class PoidsIn(_Base):
    poids_kg: float = Field(ge=2, le=400)
    mesure_le: datetime
    commentaire: str | None = Field(default=None, max_length=500)
    _d = field_validator("mesure_le")(classmethod(lambda c, v: _not_future_dt(v)))

    def to_db(self) -> dict:
        return self.model_dump(exclude={"id_client"})


class Hba1cIn(_Base):
    valeur_pct: float = Field(ge=3.0, le=20.0)
    prelevee_le: date
    laboratoire: str | None = Field(default=None, max_length=150)
    source: Literal["PATIENT", "LABORATOIRE", "PROFESSIONNEL"] = "PATIENT"
    _d = field_validator("prelevee_le")(classmethod(lambda c, v: _not_future_d(v)))

    def to_db(self) -> dict:
        return self.model_dump(exclude={"id_client"})


class InsulineIn(_Base):
    type_insuline: Literal["RAPIDE", "LENTE", "MIXTE", "AUTRE"]
    unites: float = Field(gt=0, le=200)
    injectee_le: datetime
    id_ligne: UUID | None = None
    commentaire: str | None = Field(default=None, max_length=500)
    _d = field_validator("injectee_le")(classmethod(lambda c, v: _not_future_dt(v)))

    def to_db(self) -> dict:
        return self.model_dump(exclude={"id_client"})


class ExamenIn(_Base):
    type_examen: Literal["FOND_OEIL", "PIEDS", "FONCTION_RENALE", "BILAN_LIPIDIQUE", "DENTAIRE", "AUTRE"]
    realise_le: date
    resultat: str | None = Field(default=None, max_length=2000)
    prochaine_echeance: date | None = None
    _d = field_validator("realise_le")(classmethod(lambda c, v: _not_future_d(v)))

    @model_validator(mode="after")
    def _ech(self):
        if self.prochaine_echeance is None:
            self.prochaine_echeance = self.realise_le + timedelta(days=365)
        if self.prochaine_echeance < self.realise_le:
            raise ValueError("L'échéance suivante doit être postérieure à la date de réalisation")
        return self

    def to_db(self) -> dict:
        return self.model_dump(exclude={"id_client"})


class RepasIn(_Base):
    type_repas: Literal["PETIT_DEJEUNER", "DEJEUNER", "DINER", "COLLATION"]
    description: str | None = Field(default=None, max_length=1000)
    glucides_estimes_g: float | None = Field(default=None, ge=0, le=1000)
    repas_le: datetime
    _d = field_validator("repas_le")(classmethod(lambda c, v: _not_future_dt(v)))

    def to_db(self) -> dict:
        return self.model_dump(exclude={"id_client"})


class ActiviteIn(_Base):
    type_activite: str = Field(min_length=2, max_length=100)
    duree_min: int = Field(gt=0, le=1440)
    intensite: Literal["LEGERE", "MODEREE", "INTENSE"]
    realisee_le: datetime
    _d = field_validator("realisee_le")(classmethod(lambda c, v: _not_future_dt(v)))

    def to_db(self) -> dict:
        return self.model_dump(exclude={"id_client"})


@dataclass
class TypeMesure:
    key: str
    table: str
    pk: str
    date_col: str
    portee: str
    model: type[BaseModel]
    libelle: str
    has_client: bool = True
    pro_write: bool = False       # matrice §7 : le pro peut ajouter (HbA1c, examens)
    pro_edit: bool = False
    filtre: str | None = None      # colonne filtrable (contexte, type_repas…)
    extra_cols: list[str] = field(default_factory=list)
    evaluate: Callable[[Connection, Any, dict], list] | None = None


def _eval_gly(c, pid, row):
    return eng.evaluer_glycemie(c, pid, row["id_mesure"], float(row["valeur_g_l"]))


def _eval_ten(c, pid, row):
    return eng.evaluer_tension(c, pid, row["id_mesure"])


def _eval_poi(c, pid, row):
    return eng.evaluer_poids(c, pid, row["id_mesure"])


def _eval_hba(c, pid, row):
    return eng.evaluer_hba1c(c, pid, row["id_mesure"], float(row["valeur_pct"]))


def _eval_ins(c, pid, row):
    return eng.evaluer_insuline(c, pid, row["id_dose"], float(row["unites"]), row["id_ligne"])


TYPES: dict[str, TypeMesure] = {t.key: t for t in [
    TypeMesure("glycemies", "mesure_glycemie", "id_mesure", "mesure_le", "GLYCEMIE", GlycemieIn, "glycémie", filtre="contexte",
               extra_cols=["source"], evaluate=_eval_gly),
    TypeMesure("tensions", "mesure_tension", "id_mesure", "mesure_le", "TENSION", TensionIn, "tension", extra_cols=["source"], evaluate=_eval_ten),
    TypeMesure("poids", "mesure_poids", "id_mesure", "mesure_le", "POIDS", PoidsIn, "poids", extra_cols=["source"], evaluate=_eval_poi),
    TypeMesure("hba1c", "mesure_hba1c", "id_mesure", "prelevee_le", "HBA1C", Hba1cIn, "HbA1c", has_client=False, pro_write=True,
               evaluate=_eval_hba),
    TypeMesure("insuline", "dose_insuline", "id_dose", "injectee_le", "INSULINE", InsulineIn, "dose d'insuline", filtre="type_insuline",
               evaluate=_eval_ins),
    TypeMesure("examens", "examen_complication", "id_examen", "realise_le", "BILAN", ExamenIn, "examen", has_client=False,
               pro_write=True, pro_edit=True, filtre="type_examen", extra_cols=["id_professionnel"]),
    TypeMesure("repas", "repas", "id_repas", "repas_le", "ALIMENTATION", RepasIn, "repas", filtre="type_repas"),
    TypeMesure("activites", "activite_physique", "id_activite", "realisee_le", "ACTIVITE", ActiviteIn, "activité", filtre="intensite"),
]}


def _check_ligne(conn: Connection, patient_id, id_ligne) -> None:
    if id_ligne and not one(conn, """SELECT 1 AS x FROM ligne_prescription lp JOIN prescription p USING (id_prescription)
                                     WHERE lp.id_ligne=:l AND p.id_patient=:p""", l=id_ligne, p=patient_id):
        raise Invalid("Ligne de prescription inconnue pour ce patient", "id_ligne")


def enregistrer(conn: Connection, t: TypeMesure, patient_id, body: BaseModel, *, auteur_id, source: str = "MANUELLE",
                ip: str | None = None, pro_id=None) -> tuple[dict, bool, list]:
    """Insère une mesure. Renvoie (ligne, créée?, alertes). Idempotent si id_client est fourni (RG-22)."""
    if not one(conn, "SELECT 1 AS x FROM patient WHERE id_patient=:p", p=patient_id):
        raise Invalid("Profil patient à compléter avant toute saisie (PAT-01)")
    data = body.to_db()  # type: ignore[attr-defined]
    id_client = getattr(body, "id_client", None)
    if t.key == "insuline":
        _check_ligne(conn, patient_id, data.get("id_ligne"))
    if t.has_client and id_client:
        exist = one(conn, f"SELECT * FROM {t.table} WHERE id_patient=:p AND id_client=:c", p=patient_id, c=id_client)
        if exist:
            return exist, False, []
        data["id_client"] = id_client
    if "source" in t.extra_cols and t.key in ("glycemies", "tensions", "poids"):
        data["source"] = source
    if t.key == "hba1c":
        data["saisi_par"] = auteur_id
        if pro_id:
            data["source"] = "PROFESSIONNEL"
    if t.key == "examens":
        data["id_professionnel"] = pro_id
    cols = ", ".join(data)
    vals = ", ".join(f":{k}" for k in data)
    row = one(conn, f"INSERT INTO {t.table} (id_patient, {cols}) VALUES (:id_patient, {vals}) RETURNING *", id_patient=patient_id, **data)
    audit(conn, "CREATION_MESURE", user_id=auteur_id, entite=t.table, id_entite=row[t.pk], patient=patient_id,
          details={"apres": data, "source": source}, ip=ip)
    alerts = t.evaluate(conn, patient_id, row) if t.evaluate else []
    return row, True, alerts
