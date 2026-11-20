"""Moteur de règles d'alerte (ALE-01, ALE-04, GLY-05, TEN-03, POI-03, HBA-05, INS-03, TRT-04, BIL-04, RG-14, RG-15)."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Connection

from app.db.session import all_, one, run, scalar
from app.services.notifications import notify

GRAVITE_ORDRE = {"INFO": 0, "MODEREE": 1, "ELEVEE": 2, "CRITIQUE": 3}
PORTEE = {"glycemie": "GLYCEMIE", "tension": "TENSION", "poids": "POIDS", "hba1c": "HBA1C", "insuline": "INSULINE",
          "examen": "BILAN", "observance": "TRAITEMENTS", "prediction": "IA"}
EXAMENS = {"FOND_OEIL": "Fond d'œil", "PIEDS": "Examen des pieds", "FONCTION_RENALE": "Fonction rénale",
           "BILAN_LIPIDIQUE": "Bilan lipidique", "DENTAIRE": "Bilan dentaire", "AUTRE": "Autre examen"}


def _fmt(v) -> str:
    if isinstance(v, (float, Decimal)):
        return f"{float(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return str(v)


def _compare(op: str, v: float, s: float) -> bool:
    return {"<": v < s, "<=": v <= s, ">": v > s, ">=": v >= s}[op]


def _rules(conn: Connection, indicateur: str) -> list[dict]:
    rules = all_(conn, "SELECT * FROM regle_alerte WHERE active AND indicateur=:i", i=indicateur)
    return sorted(rules, key=lambda r: -GRAVITE_ORDRE[r["gravite"]])


def pros_autorises(conn: Connection, patient_id, portee: str) -> list[dict]:
    return all_(conn, "SELECT id_professionnel FROM v_acces_autorises WHERE id_patient=:p AND portee=:po", p=patient_id, po=portee)


def creer_alerte(conn: Connection, patient_id, *, regle: dict | None, indicateur: str, gravite: str, message: str,
                 id_source=None, valeur=None, id_prediction=None, dedupe: bool = True) -> dict | None:
    """Crée une alerte ou, si une alerte de la même règle est ouverte depuis moins d'1 h (RG-14),
    incrémente son compteur d'occurrences sans renotifier."""
    if regle and dedupe:
        dup = one(conn, """SELECT id_alerte FROM alerte WHERE id_patient=:p AND id_regle=:r AND statut IN ('OUVERTE','ACQUITTEE')
                           AND declenchee_le > now() - interval '1 hour' ORDER BY declenchee_le DESC LIMIT 1 FOR UPDATE""",
                  p=patient_id, r=regle["id_regle"])
        if dup:
            run(conn, """UPDATE alerte SET occurrences = occurrences + 1, derniere_occurrence_le = now(), valeur = :v,
                         id_source = COALESCE(:s, id_source) WHERE id_alerte=:a""", v=valeur, s=id_source, a=dup["id_alerte"])
            return None
    a = one(conn, """INSERT INTO alerte (id_patient, id_regle, id_prediction, indicateur, id_source, valeur, gravite, message)
                     VALUES (:p, :r, :pr, :i, :s, :v, :g, :m) RETURNING *""",
            p=patient_id, r=regle and regle["id_regle"], pr=id_prediction, i=indicateur, s=id_source, v=valeur, g=gravite, m=message)
    titre = {"CRITIQUE": "Alerte critique", "ELEVEE": "Alerte importante", "MODEREE": "Alerte", "INFO": "Information"}[gravite]
    lib = regle["libelle"] if regle else "Risque élevé (IA)"
    notify(conn, patient_id, "ALERTE", f"{titre} : {lib}", message, gravite=gravite, alerte_id=a["id_alerte"], lien="/patient/alertes")
    if GRAVITE_ORDRE[gravite] >= GRAVITE_ORDRE["ELEVEE"]:
        nom = one(conn, "SELECT prenom || ' ' || nom AS n FROM patient WHERE id_patient=:p", p=patient_id)["n"]
        for pro in pros_autorises(conn, patient_id, PORTEE.get(indicateur, "GLYCEMIE")):
            # le SMS au professionnel est réservé à l'escalade (RG-15) pour éviter la sur-sollicitation
            notify(conn, pro["id_professionnel"], "ALERTE_PATIENT", f"{titre} — {nom}", f"{lib} : {message}",
                   gravite="MODEREE", alerte_id=a["id_alerte"], lien=f"/pro/patients/{patient_id}", sms=False)
    return a


def resoudre_auto(conn: Connection, patient_id, indicateur: str) -> int:
    """ALE-04 : résolution automatique quand la valeur revient dans la cible."""
    return run(conn, """UPDATE alerte SET statut='RESOLUE', resolue_le=now() WHERE id_patient=:p AND indicateur=:i
                        AND statut IN ('OUVERTE','ACQUITTEE') AND id_prediction IS NULL""", p=patient_id, i=indicateur)


# ---------------------------------------------------------------- évaluations par indicateur
def evaluer_glycemie(conn: Connection, patient_id, mesure_id, valeur: float) -> list[dict]:
    p = one(conn, "SELECT glycemie_cible_min, glycemie_cible_max FROM patient WHERE id_patient=:p", p=patient_id)
    created, sens_declenches = [], set()
    for r in _rules(conn, "glycemie"):
        sens = "bas" if r["operateur"] in ("<", "<=") else "haut"
        if sens in sens_declenches:
            continue  # [R5] une seule alerte par sens : la plus grave
        seuil = float(r["seuil"])
        if r["utilise_cible_patient"]:
            seuil = float(p["glycemie_cible_min"] if sens == "bas" else p["glycemie_cible_max"])
        if _compare(r["operateur"], valeur, seuil):
            sens_declenches.add(sens)
            msg = r["message_modele"].format(valeur=_fmt(valeur), seuil=_fmt(seuil))
            a = creer_alerte(conn, patient_id, regle=r, indicateur="glycemie", gravite=r["gravite"], message=msg, id_source=mesure_id, valeur=valeur)
            if a:
                created.append(a)
    if not sens_declenches and float(p["glycemie_cible_min"]) <= valeur <= float(p["glycemie_cible_max"]):
        resoudre_auto(conn, patient_id, "glycemie")
    return created


def evaluer_tension(conn: Connection, patient_id, mesure_id) -> list[dict]:
    created = []
    declenche = False
    for r in _rules(conn, "tension"):
        if declenche:
            break
        last = all_(conn, """SELECT systolique, diastolique FROM mesure_tension WHERE id_patient=:p AND NOT supprime
                             ORDER BY mesure_le DESC LIMIT :n""", p=patient_id, n=r["nb_consecutif"])
        if len(last) < r["nb_consecutif"]:
            continue
        s, d = float(r["seuil"]), float(r["seuil_secondaire"] or 10_000)
        if all(_compare(r["operateur"], m["systolique"], s) or _compare(r["operateur"], m["diastolique"], d) for m in last):
            declenche = True
            v = f"{last[0]['systolique']}/{last[0]['diastolique']} mmHg"
            a = creer_alerte(conn, patient_id, regle=r, indicateur="tension", gravite=r["gravite"],
                             message=r["message_modele"].format(valeur=v), id_source=mesure_id, valeur=last[0]["systolique"])
            if a:
                created.append(a)
    if not declenche:
        last = one(conn, "SELECT systolique, diastolique FROM mesure_tension WHERE id_patient=:p AND NOT supprime ORDER BY mesure_le DESC LIMIT 1", p=patient_id)
        if last and last["systolique"] < 140 and last["diastolique"] < 90:
            resoudre_auto(conn, patient_id, "tension")
    return created


def evaluer_poids(conn: Connection, patient_id, mesure_id) -> list[dict]:
    created = []
    for r in _rules(conn, "poids"):
        jours = r["fenetre_jours"] or 30
        cur = one(conn, "SELECT poids_kg, mesure_le FROM mesure_poids WHERE id_patient=:p AND NOT supprime ORDER BY mesure_le DESC LIMIT 1", p=patient_id)
        ref = one(conn, """SELECT poids_kg FROM mesure_poids WHERE id_patient=:p AND NOT supprime
                           AND mesure_le >= CAST(:d AS timestamptz) - make_interval(days => :j) AND mesure_le < CAST(:d AS timestamptz)
                           ORDER BY mesure_le ASC LIMIT 1""", p=patient_id, d=cur["mesure_le"], j=jours)
        if not ref:
            continue
        var = abs(float(cur["poids_kg"]) - float(ref["poids_kg"])) / float(ref["poids_kg"]) * 100
        if var > float(r["seuil"]):
            a = creer_alerte(conn, patient_id, regle=r, indicateur="poids", gravite=r["gravite"],
                             message=r["message_modele"].format(valeur=_fmt(round(var, 1))), id_source=mesure_id, valeur=round(var, 1))
            if a:
                created.append(a)
    return created


def evaluer_hba1c(conn: Connection, patient_id, mesure_id, valeur: float) -> list[dict]:
    created = []
    obj = scalar(conn, "SELECT hba1c_objectif FROM patient WHERE id_patient=:p", p=patient_id)
    for r in _rules(conn, "hba1c"):
        if _compare(r["operateur"], valeur, float(r["seuil"])):
            a = creer_alerte(conn, patient_id, regle=r, indicateur="hba1c", gravite=r["gravite"],
                             message=r["message_modele"].format(valeur=_fmt(valeur), objectif=_fmt(obj)), id_source=mesure_id, valeur=valeur)
            if a:
                created.append(a)
            break
    return created


def evaluer_insuline(conn: Connection, patient_id, dose_id, unites: float, id_ligne) -> list[dict]:
    if not id_ligne:
        return []
    prescrit = scalar(conn, "SELECT dose_unites FROM ligne_prescription WHERE id_ligne=:l", l=id_ligne)
    if not prescrit:
        return []
    created = []
    ecart = abs(unites - float(prescrit)) / float(prescrit) * 100
    for r in _rules(conn, "insuline"):
        if _compare(r["operateur"], ecart, float(r["seuil"])):
            a = creer_alerte(conn, patient_id, regle=r, indicateur="insuline", gravite=r["gravite"],
                             message=r["message_modele"].format(valeur=_fmt(unites), prescrit=_fmt(prescrit)), id_source=dose_id, valeur=unites)
            if a:
                created.append(a)
            break
    return created


def observance(conn: Connection, patient_id, jours: int) -> dict:
    r = one(conn, """SELECT COUNT(*) FILTER (WHERE pt.statut IN ('PRISE','RETARDEE')) AS effectuees,
                            COUNT(*) FILTER (WHERE pt.statut IS NOT NULL) AS echues,
                            COUNT(*) FILTER (WHERE pt.statut = 'OUBLIEE') AS oubliees
                     FROM prise_traitement pt JOIN ligne_prescription lp USING (id_ligne)
                     JOIN prescription pr USING (id_prescription)
                     WHERE pr.id_patient=:p AND pt.prevue_le BETWEEN now() - make_interval(days => :j) AND now()""", p=patient_id, j=jours)
    taux = (r["effectuees"] / r["echues"]) if r["echues"] else None
    return {"jours": jours, "prises_prevues": r["echues"], "prises_effectuees": r["effectuees"], "oublis": r["oubliees"],
            "taux": round(taux, 3) if taux is not None else None}


def evaluer_observance(conn: Connection, patient_id) -> list[dict]:
    created = []
    for r in _rules(conn, "observance"):
        o = observance(conn, patient_id, r["fenetre_jours"] or 30)
        if o["taux"] is not None and o["prises_prevues"] >= 6 and _compare(r["operateur"], o["taux"], float(r["seuil"])):
            # anti-doublon plus large pour un indicateur lent : 1 alerte ouverte à la fois
            if one(conn, "SELECT 1 AS x FROM alerte WHERE id_patient=:p AND id_regle=:r AND statut IN ('OUVERTE','ACQUITTEE')", p=patient_id, r=r["id_regle"]):
                continue
            a = creer_alerte(conn, patient_id, regle=r, indicateur="observance", gravite=r["gravite"],
                             message=r["message_modele"].format(valeur=round(o["taux"] * 100)), valeur=o["taux"])
            if a:
                created.append(a)
        elif o["taux"] is not None and o["taux"] >= float(r["seuil"]):
            resoudre_auto(conn, patient_id, "observance")
    return created


def evaluer_examens(conn: Connection, patient_id) -> list[dict]:
    """BIL-04 : un examen dont le dernier passage date de plus de N jours."""
    created = []
    for r in _rules(conn, "examen"):
        en_retard = all_(conn, """SELECT type_examen, max(realise_le) AS dernier FROM examen_complication
                                  WHERE id_patient=:p AND NOT supprime GROUP BY type_examen
                                  HAVING max(realise_le) < CURRENT_DATE - CAST(:j AS int)""", p=patient_id, j=int(r["seuil"]))
        for ex in en_retard:
            if one(conn, """SELECT 1 AS x FROM alerte WHERE id_patient=:p AND id_regle=:r AND statut IN ('OUVERTE','ACQUITTEE')
                            AND message LIKE '%' || :lib || '%'""", p=patient_id, r=r["id_regle"], lib=EXAMENS[ex["type_examen"]]):
                continue
            a = creer_alerte(conn, patient_id, regle=r, indicateur="examen", dedupe=False, gravite=r["gravite"],
                             message=r["message_modele"].format(examen=EXAMENS[ex["type_examen"]]))
            if a:
                created.append(a)
    return created
