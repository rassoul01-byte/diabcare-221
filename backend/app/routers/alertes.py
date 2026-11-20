"""ALE-02 à ALE-04 : consultation, acquittement, résolution."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.core.audit import audit
from app.core.deps import DB, PatientOrPro, ensure_access
from app.core.errors import Conflict, Forbidden, NotFound
from app.db.session import all_, one, run, scalar
from app.services.alertes import PORTEE

router = APIRouter(tags=["Alertes"])

# Portée requise selon l'indicateur de l'alerte (le pro ne voit que ce qui lui est partagé)
PORTEE_SQL = "CASE a.indicateur " + " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in PORTEE.items()) + " END"


class AlerteAction(BaseModel):
    action: Literal["ACQUITTER", "RESOUDRE"]
    commentaire: str | None = Field(default=None, max_length=500)


@router.get("/alertes", summary="ALE-02 Lister les alertes")
def lister(db: DB, user: PatientOrPro, statut: str | None = None, gravite: str | None = None, patient_id: str | None = None,
           page: int = Query(1, ge=1), taille: int = Query(50, ge=1, le=200)):
    params = {"st": statut, "g": gravite, "pid": patient_id, "u": user.id, "lim": taille, "off": (page - 1) * taille}
    filtres = """(CAST(:st AS TEXT) IS NULL OR a.statut::text = ANY(string_to_array(CAST(:st AS TEXT), ',')))
                 AND (CAST(:g AS TEXT) IS NULL OR a.gravite::text = ANY(string_to_array(CAST(:g AS TEXT), ',')))"""
    if user.is_patient:
        where = f"a.id_patient = :u AND {filtres}"
    else:
        where = f"""EXISTS (SELECT 1 FROM v_acces_autorises va WHERE va.id_professionnel=:u AND va.id_patient=a.id_patient
                    AND va.portee::text = {PORTEE_SQL}) AND (CAST(:pid AS UUID) IS NULL OR a.id_patient = CAST(:pid AS UUID)) AND {filtres}"""
    total = scalar(db, f"SELECT count(*) FROM alerte a WHERE {where}", **params)
    items = all_(db, f"""SELECT a.*, r.code AS regle_code, r.libelle AS regle_libelle, p.nom, p.prenom
                         FROM alerte a LEFT JOIN regle_alerte r USING (id_regle) JOIN patient p USING (id_patient)
                         WHERE {where}
                         ORDER BY (a.statut='OUVERTE') DESC, CASE a.gravite WHEN 'CRITIQUE' THEN 0 WHEN 'ELEVEE' THEN 1 WHEN 'MODEREE' THEN 2 ELSE 3 END,
                                  a.declenchee_le DESC LIMIT :lim OFFSET :off""", **params)
    return {"items": items, "total": total, "page": page}


@router.patch("/alertes/{alerte_id}", summary="ALE-03 / ALE-04 Acquitter ou résoudre")
def agir(alerte_id: str, body: AlerteAction, db: DB, user: PatientOrPro):
    a = one(db, "SELECT * FROM alerte WHERE id_alerte=:i FOR UPDATE", i=alerte_id)
    if not a:
        raise NotFound("Alerte")
    ensure_access(db, user, str(a["id_patient"]), PORTEE.get(a["indicateur"], "GLYCEMIE"), write=True)
    if body.action == "ACQUITTER":
        if a["statut"] != "OUVERTE":
            raise Conflict("Seule une alerte ouverte peut être acquittée")
        run(db, "UPDATE alerte SET statut='ACQUITTEE', acquittee_par=:u, acquittee_le=now() WHERE id_alerte=:i", u=user.id, i=alerte_id)
    else:
        if user.is_patient:
            raise Forbidden("La résolution d'une alerte est réservée au professionnel (ALE-04)")
        if a["statut"] == "RESOLUE":
            raise Conflict("Alerte déjà résolue")
        run(db, """UPDATE alerte SET statut='RESOLUE', resolue_par=:u, resolue_le=now(),
                   acquittee_par=COALESCE(acquittee_par, :u), acquittee_le=COALESCE(acquittee_le, now()) WHERE id_alerte=:i""",
            u=user.id, i=alerte_id)
    audit(db, f"ALERTE_{body.action}", user_id=user.id, entite="alerte", id_entite=alerte_id, patient=a["id_patient"],
          details={"commentaire": body.commentaire}, ip=user.ip)
    return one(db, "SELECT * FROM alerte WHERE id_alerte=:i", i=alerte_id)
