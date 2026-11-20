"""IAM-01 à IAM-07 : variables, inférence, explications.

Modèle V1 : régression logistique standardisée (scikit-learn à l'entraînement, numpy à l'inférence).
Pour un modèle linéaire, la contribution coef_i × (x_i − moyenne_i) / écart-type_i est exactement la valeur
de Shapley (hypothèse d'indépendance des variables) : l'explication est donc fidèle au modèle (IAM-03).
"""
from __future__ import annotations

import json
import math

from sqlalchemy import Connection

from app.core.audit import _default, audit
from app.db.session import all_, one
from app.services import alertes as eng

AVERTISSEMENT = "Aide au suivi : cette estimation ne remplace pas un avis médical."
MIN_JOURS = 14

# nom, libellé lisible, explication si la variable AUGMENTE le risque, si elle le DIMINUE
FEATURES: list[tuple[str, str, str, str]] = [
    ("gly_moy_7j", "Glycémie moyenne (7 j)", "glycémie moyenne récente élevée", "glycémie moyenne récente bien contrôlée"),
    ("gly_moy_30j", "Glycémie moyenne (30 j)", "glycémie moyenne du mois élevée", "glycémie moyenne du mois maîtrisée"),
    ("gly_tendance", "Tendance glycémique", "hausse récente de la glycémie moyenne", "baisse récente de la glycémie moyenne"),
    ("gly_cv", "Variabilité glycémique (CV %)", "glycémie très variable", "glycémie stable"),
    ("tir_30j", "Temps dans la cible (%)", "peu de mesures dans la cible", "bon temps passé dans la cible"),
    ("nb_hypo_30j", "Hypoglycémies (30 j)", "hypoglycémies répétées", "pas d'hypoglycémie récente"),
    ("nb_hyper_severe_30j", "Hyperglycémies sévères (30 j)", "hyperglycémies sévères récentes", "pas d'hyperglycémie sévère"),
    ("hba1c_ecart", "Écart HbA1c / objectif", "HbA1c au-dessus de l'objectif", "HbA1c proche de l'objectif"),
    ("observance_30j", "Observance (30 j)", "baisse de l'observance du traitement", "bonne observance du traitement"),
    ("oublis_consecutifs", "Oublis consécutifs", "plusieurs prises oubliées d'affilée", "pas d'oubli récent"),
    ("activite_min_sem", "Activité physique (min/sem)", "faible activité physique", "activité physique régulière"),
    ("tension_sys_30j", "Tension systolique moyenne", "tension artérielle élevée", "tension artérielle maîtrisée"),
    ("mesures_par_sem", "Mesures par semaine", "peu de mesures saisies", "suivi régulier des mesures"),
    ("jours_sans_mesure", "Jours depuis la dernière mesure", "aucune mesure depuis plusieurs jours", "mesures récentes"),
    ("age", "Âge", "âge plus avancé", "âge plus jeune"),
    ("type1", "Diabète de type 1", "diabète de type 1", "—"),
]
NAMES = [f[0] for f in FEATURES]


def _f(v):
    return None if v is None else float(v)


def calculer_variables(conn: Connection, patient_id) -> dict:
    """IAM-01 : agrégats glissants reproductibles (une seule requête par famille)."""
    p = one(conn, """SELECT glycemie_cible_min mi, glycemie_cible_max ma, hba1c_objectif, type_diabete,
                     date_part('year', age(date_naissance))::int AS age FROM patient WHERE id_patient=:p""", p=patient_id)
    g = one(conn, """SELECT
          avg(valeur_g_l) FILTER (WHERE mesure_le >= now() - interval '7 days') AS m7,
          avg(valeur_g_l) FILTER (WHERE mesure_le >= now() - interval '30 days') AS m30,
          avg(valeur_g_l) FILTER (WHERE mesure_le <  now() - interval '7 days' AND mesure_le >= now() - interval '30 days') AS m_prec,
          stddev_pop(valeur_g_l) FILTER (WHERE mesure_le >= now() - interval '30 days') AS sd30,
          avg((valeur_g_l BETWEEN :mi AND :ma)::int) FILTER (WHERE mesure_le >= now() - interval '30 days') AS tir,
          count(*) FILTER (WHERE valeur_g_l < :mi AND mesure_le >= now() - interval '30 days') AS hypo,
          count(*) FILTER (WHERE valeur_g_l > 2.5 AND mesure_le >= now() - interval '30 days') AS hyper_sev,
          count(*) FILTER (WHERE mesure_le >= now() - interval '28 days') AS n28,
          extract(epoch FROM now() - max(mesure_le)) / 86400 AS jours_sans,
          extract(epoch FROM now() - min(mesure_le)) / 86400 AS anciennete
        FROM mesure_glycemie WHERE id_patient=:p AND NOT supprime""", p=patient_id, mi=p["mi"], ma=p["ma"])
    h = one(conn, "SELECT valeur_pct FROM mesure_hba1c WHERE id_patient=:p AND NOT supprime ORDER BY prelevee_le DESC LIMIT 1", p=patient_id)
    t = one(conn, "SELECT avg(systolique) s FROM mesure_tension WHERE id_patient=:p AND NOT supprime AND mesure_le >= now() - interval '30 days'", p=patient_id)
    a = one(conn, "SELECT coalesce(sum(duree_min),0) / 4.0 AS m FROM activite_physique WHERE id_patient=:p AND NOT supprime AND realisee_le >= now() - interval '28 days'", p=patient_id)
    obs = eng.observance(conn, patient_id, 30)
    last = [r["statut"] for r in all_(conn, """SELECT pt.statut FROM prise_traitement pt JOIN ligne_prescription USING (id_ligne)
            JOIN prescription pr USING (id_prescription) WHERE pr.id_patient=:p AND pt.statut IS NOT NULL ORDER BY pt.prevue_le DESC LIMIT 20""", p=patient_id)]
    oublis = 0
    for s in last:
        if s != "OUBLIEE":
            break
        oublis += 1
    m7, m30, mprec, sd30 = _f(g["m7"]), _f(g["m30"]), _f(g["m_prec"]), _f(g["sd30"])
    hba1c = _f(h["valeur_pct"]) if h else (round((m30 * 100 + 46.7) / 28.7, 1) if m30 else None)
    return {
        "gly_moy_7j": m7, "gly_moy_30j": m30,
        "gly_tendance": (m7 - mprec) if (m7 is not None and mprec is not None) else 0.0,
        "gly_cv": (sd30 / m30 * 100) if (sd30 is not None and m30) else None,
        "tir_30j": _f(g["tir"]) * 100 if g["tir"] is not None else None,
        "nb_hypo_30j": float(g["hypo"]), "nb_hyper_severe_30j": float(g["hyper_sev"]),
        "hba1c_ecart": (hba1c - float(p["hba1c_objectif"])) if hba1c is not None else None,
        "observance_30j": obs["taux"],  # None si aucun traitement : imputé à la moyenne (contribution nulle)
        "oublis_consecutifs": float(oublis),
        "activite_min_sem": float(a["m"]),
        "tension_sys_30j": _f(t["s"]),
        "mesures_par_sem": float(g["n28"]) / 4.0,
        "jours_sans_mesure": _f(g["jours_sans"]) if g["jours_sans"] is not None else 30.0,
        "age": float(p["age"]), "type1": 1.0 if p["type_diabete"] == "TYPE_1" else 0.0,
        "_anciennete_jours": _f(g["anciennete"]) or 0.0,
    }


def modele_actif(conn: Connection) -> dict | None:
    return one(conn, "SELECT * FROM modele_ml WHERE actif AND nom='risque_desequilibre' LIMIT 1")


def inferer(params: dict, x: dict) -> tuple[float, list[dict], dict]:
    """Renvoie (score, facteurs triés, variables utilisées)."""
    means, stds, coefs = params["means"], params["stds"], params["coefs"]
    z_sum, contribs, used = params["intercept"], [], {}
    for i, name in enumerate(NAMES):
        v = x.get(name)
        imputed = v is None
        v = means[i] if imputed else v
        used[name] = None if imputed else round(v, 3)
        c = coefs[i] * (v - means[i]) / (stds[i] or 1)
        z_sum += c
        contribs.append((name, c, imputed))
    score = 1 / (1 + math.exp(-z_sum))
    facteurs = []
    for name, c, imputed in sorted(contribs, key=lambda t: -abs(t[1])):
        if imputed or abs(c) < 0.05:
            continue
        _, lib, plus, moins = FEATURES[NAMES.index(name)]
        if c < 0 and moins == "—":
            continue
        facteurs.append({"variable": name, "libelle": lib, "impact": round(c, 3), "sens": "hausse" if c > 0 else "baisse",
                         "explication": plus if c > 0 else moins, "valeur": used[name]})
    return round(score, 3), facteurs[:6], used


def niveau(params: dict, score: float) -> str:
    s = params.get("seuils", {"modere": 0.35, "eleve": 0.65})
    return "ELEVE" if score >= s["eleve"] else "MODERE" if score >= s["modere"] else "FAIBLE"


class PasAssezDeDonnees(Exception):
    pass


def predire(conn: Connection, patient_id, *, auteur=None, ip=None) -> dict:
    """IAM-02 / 04 / 05 : calcule, enregistre, alerte si ELEVE. Contrôle RG-16."""
    p = one(conn, "SELECT consentement_ia FROM patient WHERE id_patient=:p", p=patient_id)
    if not p or not p["consentement_ia"]:
        raise PermissionError("Le patient n'a pas accordé le consentement IA (RG-16)")
    m = modele_actif(conn)
    if not m:
        raise LookupError("Aucun modèle actif")
    x = calculer_variables(conn, patient_id)
    if x["_anciennete_jours"] < MIN_JOURS or x["mesures_par_sem"] * 4 < 8:
        raise PasAssezDeDonnees(f"Au moins {MIN_JOURS} jours de données sont nécessaires (RG-16)")
    score, facteurs, used = inferer(m["parametres"], x)
    niv = niveau(m["parametres"], score)
    pr = one(conn, """INSERT INTO prediction_risque (id_patient, id_modele, score, niveau, facteurs, variables, horizon_jours)
                      VALUES (:p, :m, :s, :n, CAST(:f AS JSONB), CAST(:v AS JSONB), 30) RETURNING *""",
             p=patient_id, m=m["id_modele"], s=score, n=niv, f=json.dumps(facteurs, ensure_ascii=False),
             v=json.dumps(used, default=_default))
    audit(conn, "PREDICTION_IA", user_id=auteur, entite="prediction_risque", id_entite=pr["id_prediction"], patient=patient_id,
          details={"modele": f"{m['nom']}:{m['version']}", "score": score, "niveau": niv}, ip=ip)
    if niv == "ELEVE" and not one(conn, """SELECT 1 AS x FROM alerte WHERE id_patient=:p AND id_prediction IS NOT NULL
                                           AND statut IN ('OUVERTE','ACQUITTEE')""", p=patient_id):
        top = ", ".join(f["explication"] for f in facteurs[:3] if f["sens"] == "hausse")
        eng.creer_alerte(conn, patient_id, regle=None, indicateur="prediction", gravite="ELEVEE", id_prediction=pr["id_prediction"],
                         valeur=score, message=f"Risque de déséquilibre élevé (score {score:.2f}). Facteurs : {top or 'multiples'}. {AVERTISSEMENT}")
    return {**pr, "modele_version": m["version"], "avertissement": AVERTISSEMENT}

