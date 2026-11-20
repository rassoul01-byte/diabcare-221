"""PRO-01 à PRO-04, SUI-03 : tableau de bord du professionnel."""
from datetime import date, timedelta

from fastapi import APIRouter

from app.core.deps import DB, Pro
from app.db.session import all_, one

router = APIRouter(prefix="/pro", tags=["Tableau de bord professionnel"])


@router.get("/patients", summary="SUI-03 / PRO-01 Patients suivis triés par risque")
def patients(db: DB, user: Pro, risque: str | None = None, avec_alertes: bool = False, q: str | None = None):
    rows = all_(db, """
        WITH acces AS (SELECT id_patient, array_agg(portee::text) AS portees FROM v_acces_autorises WHERE id_professionnel=:u GROUP BY 1)
        SELECT p.id_patient, p.nom, p.prenom, p.type_diabete, date_part('year', age(p.date_naissance))::int AS age, p.region,
               s.date_debut, coalesce(a.portees, '{}') AS portees,
               CASE WHEN 'IA' = ANY(a.portees) AND p.consentement_ia THEN
                    (SELECT row_to_json(x) FROM (SELECT niveau, score, calculee_le FROM prediction_risque r WHERE r.id_patient=p.id_patient ORDER BY calculee_le DESC LIMIT 1) x)
               END AS risque,
               CASE WHEN 'GLYCEMIE' = ANY(a.portees) THEN
                    (SELECT row_to_json(x) FROM (SELECT valeur_g_l, mesure_le, contexte FROM v_derniere_glycemie g WHERE g.id_patient=p.id_patient) x)
               END AS derniere_glycemie,
               CASE WHEN 'GLYCEMIE' = ANY(a.portees) THEN (SELECT pct_dans_cible FROM v_stats_glycemie_30j v WHERE v.id_patient=p.id_patient) END AS tir_30j,
               CASE WHEN 'TRAITEMENTS' = ANY(a.portees) THEN (SELECT round(taux_observance, 3) FROM v_observance_30j o WHERE o.id_patient=p.id_patient) END AS observance_30j,
               (SELECT count(*) FROM alerte al WHERE al.id_patient=p.id_patient AND al.statut='OUVERTE'
                  AND (CASE al.indicateur WHEN 'glycemie' THEN 'GLYCEMIE' WHEN 'tension' THEN 'TENSION' WHEN 'poids' THEN 'POIDS'
                       WHEN 'hba1c' THEN 'HBA1C' WHEN 'insuline' THEN 'INSULINE' WHEN 'examen' THEN 'BILAN' WHEN 'observance' THEN 'TRAITEMENTS'
                       WHEN 'prediction' THEN 'IA' END) = ANY(a.portees)) AS alertes_ouvertes,
               (SELECT count(*) FROM alerte al WHERE al.id_patient=p.id_patient AND al.statut='OUVERTE' AND al.gravite='CRITIQUE'
                  AND al.indicateur='glycemie' AND 'GLYCEMIE' = ANY(a.portees)) AS alertes_critiques
        FROM suivi_patient s JOIN patient p USING (id_patient) LEFT JOIN acces a USING (id_patient)
        WHERE s.id_professionnel=:u AND s.statut='ACTIF'
          AND (CAST(:q AS TEXT) IS NULL OR (p.nom || ' ' || p.prenom) ILIKE '%' || CAST(:q AS TEXT) || '%')""", u=user.id, q=q)
    ordre = {"ELEVE": 0, "MODERE": 1, "FAIBLE": 2}
    if risque:
        rows = [r for r in rows if r["risque"] and r["risque"]["niveau"] == risque]
    if avec_alertes:
        rows = [r for r in rows if r["alertes_ouvertes"]]
    rows.sort(key=lambda r: (-r["alertes_critiques"], ordre.get((r["risque"] or {}).get("niveau"), 3), -r["alertes_ouvertes"], r["nom"]))
    return rows


@router.get("/dashboard", summary="PRO-01 Compteurs")
def dashboard(db: DB, user: Pro):
    pts = patients(db, user)
    rdv = all_(db, """SELECT r.*, p.nom AS patient_nom, p.prenom AS patient_prenom FROM rendez_vous r JOIN patient p USING (id_patient)
                      WHERE r.id_professionnel=:u AND r.debut >= CURRENT_DATE AND r.debut < CURRENT_DATE + 1 AND r.statut IN ('PROPOSE','CONFIRME')
                      ORDER BY r.debut""", u=user.id)
    demandes = one(db, "SELECT count(*) AS n FROM suivi_patient WHERE id_professionnel=:u AND statut='EN_ATTENTE' AND initiateur='PATIENT'", u=user.id)["n"]
    rdv_a_confirmer = one(db, "SELECT count(*) AS n FROM rendez_vous WHERE id_professionnel=:u AND statut='PROPOSE' AND propose_par='PATIENT' AND debut > now()", u=user.id)["n"]
    return {
        "patients_suivis": len(pts),
        "patients_risque_eleve": sum(1 for p in pts if (p["risque"] or {}).get("niveau") == "ELEVE"),
        "alertes_ouvertes": sum(p["alertes_ouvertes"] for p in pts),
        "alertes_critiques": sum(p["alertes_critiques"] for p in pts),
        "observance_moyenne": round(sum(float(p["observance_30j"]) for p in pts if p["observance_30j"] is not None) /
                                    max(1, sum(1 for p in pts if p["observance_30j"] is not None)), 3) if any(p["observance_30j"] is not None for p in pts) else None,
        "demandes_en_attente": demandes, "rdv_a_confirmer": rdv_a_confirmer,
        "rdv_du_jour": rdv, "prioritaires": pts[:6],
    }


@router.get("/agenda", summary="PRO-04 Agenda")
def agenda(db: DB, user: Pro, debut: date | None = None, jours: int = 7):
    debut = debut or date.today()
    return all_(db, """SELECT r.*, p.nom AS patient_nom, p.prenom AS patient_prenom FROM rendez_vous r JOIN patient p USING (id_patient)
                       WHERE r.id_professionnel=:u AND r.debut >= :d AND r.debut < :f AND r.statut NOT IN ('ANNULE') ORDER BY r.debut""",
                u=user.id, d=debut, f=debut + timedelta(days=min(jours, 62)))
