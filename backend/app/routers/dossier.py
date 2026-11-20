"""PAT-02 (synthèse), PAT-04 (chronologie), PAT-05 / UC-11 (export PDF / CSV)."""
import csv
import io
from datetime import date, datetime

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.core.audit import audit
from app.core.deps import DB, Patient, PatientOrPro, ensure_access, has_access
from app.core.errors import NotFound
from app.db.session import all_, one
from app.services import alertes as eng

router = APIRouter(tags=["Dossier patient"])

# type -> (portée, SQL de la chronologie)
TIMELINE = {
    "glycemie": ("GLYCEMIE", "SELECT 'glycemie' AS type, mesure_le AS le, valeur_g_l::text || ' g/L' AS valeur, contexte::text AS detail, id_mesure AS id FROM mesure_glycemie WHERE id_patient=:p AND NOT supprime"),
    "tension": ("TENSION", "SELECT 'tension', mesure_le, systolique || '/' || diastolique || ' mmHg', coalesce(frequence_cardiaque || ' bpm', ''), id_mesure FROM mesure_tension WHERE id_patient=:p AND NOT supprime"),
    "poids": ("POIDS", "SELECT 'poids', mesure_le, poids_kg::text || ' kg', '', id_mesure FROM mesure_poids WHERE id_patient=:p AND NOT supprime"),
    "hba1c": ("HBA1C", "SELECT 'hba1c', prelevee_le::timestamptz, valeur_pct::text || ' %', coalesce(laboratoire, ''), id_mesure FROM mesure_hba1c WHERE id_patient=:p AND NOT supprime"),
    "insuline": ("INSULINE", "SELECT 'insuline', injectee_le, unites::text || ' UI', type_insuline::text, id_dose FROM dose_insuline WHERE id_patient=:p AND NOT supprime"),
    "examen": ("BILAN", "SELECT 'examen', realise_le::timestamptz, type_examen::text, coalesce(resultat, ''), id_examen FROM examen_complication WHERE id_patient=:p AND NOT supprime"),
    "repas": ("ALIMENTATION", "SELECT 'repas', repas_le, type_repas::text, coalesce(description, '') || coalesce(' — ' || glucides_estimes_g || ' g glucides', ''), id_repas FROM repas WHERE id_patient=:p AND NOT supprime"),
    "activite": ("ACTIVITE", "SELECT 'activite', realisee_le, duree_min || ' min', type_activite || ' (' || intensite || ')', id_activite FROM activite_physique WHERE id_patient=:p AND NOT supprime"),
    "alerte": ("GLYCEMIE", "SELECT 'alerte', declenchee_le, gravite::text, message, id_alerte FROM alerte WHERE id_patient=:p"),
}


def _types_autorises(db, user, patient_id) -> list[str]:
    if user.is_patient:
        ensure_access(db, user, patient_id, "GLYCEMIE")
        return list(TIMELINE)
    ok = [k for k, (portee, _) in TIMELINE.items() if has_access(db, user.id, patient_id, portee)]
    if not ok:
        ensure_access(db, user, patient_id, "GLYCEMIE")  # journalise et lève 403
    ensure_access(db, user, patient_id, TIMELINE[ok[0]][0])  # journalise la lecture
    return ok


@router.get("/patients/{patient_id}/synthese", summary="PAT-02 Vue synthétique du dossier")
def synthese(patient_id: str, db: DB, user: PatientOrPro):
    types = _types_autorises(db, user, patient_id)
    p = one(db, """SELECT nom, prenom, type_diabete, glycemie_cible_min, glycemie_cible_max, hba1c_objectif, consentement_ia,
                   sous_insuline, date_part('year', age(date_naissance))::int AS age FROM patient WHERE id_patient=:p""", p=patient_id)
    if not p:
        raise NotFound("Patient")
    out: dict = {"patient": p, "autorise": types}
    if "glycemie" in types:
        out["derniere_glycemie"] = one(db, "SELECT valeur_g_l, contexte, mesure_le FROM v_derniere_glycemie WHERE id_patient=:p", p=patient_id)
        out["glycemie_30j"] = one(db, "SELECT nb_mesures, moyenne_g_l, pct_dans_cible FROM v_stats_glycemie_30j WHERE id_patient=:p", p=patient_id)
        out["sparkline"] = all_(db, """SELECT mesure_le AS le, valeur_g_l AS v FROM mesure_glycemie WHERE id_patient=:p AND NOT supprime
                                      AND mesure_le >= now() - interval '14 days' ORDER BY mesure_le""", p=patient_id)
    if "tension" in types:
        out["derniere_tension"] = one(db, "SELECT systolique, diastolique, frequence_cardiaque, mesure_le FROM mesure_tension WHERE id_patient=:p AND NOT supprime ORDER BY mesure_le DESC LIMIT 1", p=patient_id)
    if "poids" in types:
        out["dernier_poids"] = one(db, "SELECT poids_kg, mesure_le FROM mesure_poids WHERE id_patient=:p AND NOT supprime ORDER BY mesure_le DESC LIMIT 1", p=patient_id)
    if "hba1c" in types:
        out["derniere_hba1c"] = one(db, "SELECT valeur_pct, prelevee_le FROM v_derniere_hba1c WHERE id_patient=:p", p=patient_id)
    if "activite" in types:
        out["activite_semaine_min"] = one(db, "SELECT coalesce(sum(duree_min),0)::int AS m FROM activite_physique WHERE id_patient=:p AND NOT supprime AND realisee_le >= date_trunc('week', now())", p=patient_id)["m"]
    if user.is_patient or has_access(db, user.id, patient_id, "TRAITEMENTS"):
        out["traitements_actifs"] = all_(db, """SELECT m.nom_commercial, m.dosage, lp.posologie, lp.horaires FROM prescription pr
            JOIN ligne_prescription lp USING (id_prescription) JOIN medicament m USING (id_medicament)
            WHERE pr.id_patient=:p AND pr.statut='ACTIVE' AND lp.active""", p=patient_id)
        out["observance_7j"] = eng.observance(db, patient_id, 7)
        out["prochaines_prises"] = all_(db, """SELECT pt.id_prise, pt.prevue_le, pt.statut, m.nom_commercial, lp.posologie FROM prise_traitement pt
            JOIN ligne_prescription lp USING (id_ligne) JOIN medicament m USING (id_medicament) JOIN prescription pr USING (id_prescription)
            WHERE pr.id_patient=:p AND pt.prevue_le BETWEEN now() - interval '6 hours' AND now() + interval '18 hours' ORDER BY pt.prevue_le LIMIT 8""", p=patient_id)
    col = "id_patient"
    out["prochains_rdv"] = all_(db, f"""SELECT r.id_rdv, r.debut, r.fin, r.motif, r.statut, r.lieu_ou_lien, ps.nom AS pro_nom, ps.prenom AS pro_prenom
        FROM rendez_vous r JOIN professionnel_sante ps USING (id_professionnel)
        WHERE r.{col}=:p AND r.debut >= now() AND r.statut IN ('PROPOSE','CONFIRME')
        {'' if user.is_patient else 'AND r.id_professionnel = CAST(:u AS UUID)'} ORDER BY r.debut LIMIT 3""", p=patient_id, u=user.id)
    out["alertes_ouvertes"] = all_(db, """SELECT id_alerte, gravite, message, declenchee_le, indicateur, statut FROM alerte
        WHERE id_patient=:p AND statut IN ('OUVERTE','ACQUITTEE') ORDER BY declenchee_le DESC LIMIT 5""", p=patient_id) \
        if user.is_patient else []
    if p["consentement_ia"] and (user.is_patient or has_access(db, user.id, patient_id, "IA")):
        out["prediction"] = one(db, "SELECT score, niveau, facteurs, calculee_le FROM prediction_risque WHERE id_patient=:p ORDER BY calculee_le DESC LIMIT 1", p=patient_id)
    out["examens_en_retard"] = all_(db, """SELECT type_examen, max(prochaine_echeance) AS echeance FROM examen_complication
        WHERE id_patient=:p AND NOT supprime GROUP BY type_examen HAVING max(prochaine_echeance) < CURRENT_DATE""", p=patient_id) if "examen" in types else []
    return out


@router.get("/patients/{patient_id}/historique", summary="PAT-04 Chronologie filtrable")
def historique(patient_id: str, db: DB, user: PatientOrPro, types: str | None = Query(None, description="ex. glycemie,tension"),
               debut: date | None = None, fin: date | None = None, page: int = Query(1, ge=1), taille: int = Query(50, ge=1, le=200)):
    autorises = _types_autorises(db, user, patient_id)
    voulus = [t for t in (types.split(",") if types else autorises) if t in autorises]
    if not user.is_patient and "alerte" in voulus:
        voulus.remove("alerte")
    if not voulus:
        return {"items": [], "page": page}
    union = " UNION ALL ".join(f"({TIMELINE[t][1]})" for t in voulus)
    items = all_(db, f"""SELECT * FROM ({union}) x(type, le, valeur, detail, id)
                         WHERE (CAST(:d AS DATE) IS NULL OR le >= CAST(:d AS DATE)) AND (CAST(:f AS DATE) IS NULL OR le < CAST(:f AS DATE) + 1)
                         ORDER BY le DESC LIMIT :l OFFSET :o""", p=patient_id, d=debut, f=fin, l=taille, o=(page - 1) * taille)
    return {"items": items, "page": page, "types": voulus}


def _export_rows(db, patient_id) -> list[dict]:
    union = " UNION ALL ".join(f"({sql})" for _, sql in TIMELINE.values())
    return all_(db, f"SELECT * FROM ({union}) x(type, le, valeur, detail, id) ORDER BY le DESC", p=patient_id)


@router.get("/patients/me/export", summary="PAT-05 Exporter mon dossier (PDF ou CSV)")
def exporter(db: DB, user: Patient, format: str = Query("pdf", pattern="^(pdf|csv)$")):
    p = one(db, "SELECT * FROM patient WHERE id_patient=:p", p=user.id)
    if not p:
        raise NotFound("Profil")
    rows = _export_rows(db, user.id)
    audit(db, "EXPORT_DOSSIER", user_id=user.id, entite="patient", id_entite=user.id, patient=user.id,
          details={"format": format, "lignes": len(rows)}, ip=user.ip)
    stamp = datetime.now().strftime("%Y%m%d")
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(["type", "date", "valeur", "detail"])
        for r in rows:
            w.writerow([r["type"], r["le"].isoformat(), r["valeur"], r["detail"]])
        return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="diabcare-dossier-{stamp}.csv"'})
    return Response(_pdf(db, p, rows), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="diabcare-dossier-{stamp}.pdf"'})


def _pdf(db, p: dict, rows: list[dict]) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                            title="Dossier DiabCare 221")
    st = getSampleStyleSheet()
    teal = colors.HexColor("#0f766e")
    st["Title"].textColor = teal
    els = [Paragraph("DiabCare 221 — Dossier de suivi", st["Title"]),
           Paragraph(f"<b>{p['prenom']} {p['nom']}</b> · né(e) le {p['date_naissance']:%d/%m/%Y} · {p['type_diabete'].replace('_', ' ').lower()}", st["Normal"]),
           Paragraph(f"Cibles glycémiques : {p['glycemie_cible_min']}–{p['glycemie_cible_max']} g/L · Objectif HbA1c : {p['hba1c_objectif']} %", st["Normal"]),
           Paragraph(f"Export du {datetime.now():%d/%m/%Y %H:%M}", st["Italic"]), Spacer(1, 12)]
    s = one(db, "SELECT nb_mesures, moyenne_g_l, pct_dans_cible FROM v_stats_glycemie_30j WHERE id_patient=:p", p=p["id_patient"])
    if s:
        els += [Paragraph(f"30 derniers jours : {s['nb_mesures']} glycémies, moyenne {s['moyenne_g_l']} g/L, temps dans la cible {s['pct_dans_cible']} %", st["Normal"]), Spacer(1, 10)]
    data = [["Type", "Date", "Valeur", "Détail"]] + [[r["type"], r["le"].strftime("%d/%m/%Y %H:%M"), r["valeur"], Paragraph(str(r["detail"])[:200], st["BodyText"])] for r in rows[:2000]]
    t = Table(data, colWidths=[2.4 * cm, 3.2 * cm, 3.4 * cm, 8.6 * cm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), teal), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("FONTSIZE", (0, 0), (-1, -1), 8), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0fdfa")]),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    els += [t, Spacer(1, 14), Paragraph("DiabCare 221 est un outil d'aide au suivi. Il ne remplace pas une consultation médicale.", st["Italic"])]
    doc.build(els)
    return buf.getvalue()
