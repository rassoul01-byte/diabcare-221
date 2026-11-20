"""Entraînement du modèle de référence sur données SYNTHÉTIQUES (§10.4, phase 2).

Le générateur simule des patients selon des relations cliniquement plausibles (glycémie moyenne, variabilité,
observance, activité…) puis tire l'événement « déséquilibre / événement grave à 30 jours ». Il sert à amorcer
la plateforme ; il DOIT être remplacé par des données réelles pseudonymisées, avec consentement, avant
tout usage clinique. Métriques : rappel prioritaire, précision, AUC-ROC, AUC-PR, Brier, équité par sexe/âge.
"""
from __future__ import annotations

import json

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sqlalchemy import Connection

from app.db.session import one, run
from app.services.ml import NAMES

VERSION = "1.0.0"
SEUILS = {"modere": 0.35, "eleve": 0.65}


def synthetic(n: int = 6000, seed: int = 221) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    instab = rng.normal(0, 1, n)                     # facteur latent de déséquilibre
    age = rng.normal(52, 14, n).clip(12, 90)
    type1 = (rng.random(n) < 0.12).astype(float)
    sexe = (rng.random(n) < 0.55).astype(float)      # 1 = F (pour l'analyse d'équité uniquement)
    m30 = (1.35 + 0.32 * instab + 0.08 * type1 + rng.normal(0, 0.12, n)).clip(0.7, 3.5)
    m7 = (m30 + rng.normal(0.05 * instab, 0.15, n)).clip(0.6, 4)
    tendance = m7 - (m30 + rng.normal(0, 0.05, n))
    cv = (22 + 7 * instab + 6 * type1 + rng.normal(0, 4, n)).clip(8, 70)
    tir = (75 - 18 * instab - 4 * type1 + rng.normal(0, 8, n)).clip(0, 100)
    hypo = rng.poisson(np.exp(0.2 + 0.35 * (cv - 22) / 7 + 0.6 * type1)).astype(float)
    hyper = rng.poisson(np.exp(-1.2 + 0.9 * instab)).astype(float)
    hba1c_ecart = (0.6 + 1.1 * instab + rng.normal(0, 0.6, n)).clip(-3, 8)
    obs = (0.86 - 0.08 * instab + rng.normal(0, 0.08, n)).clip(0.1, 1)
    oublis = rng.poisson(np.exp(-0.5 + 2.5 * (0.85 - obs))).astype(float)
    act = (130 - 30 * instab + rng.normal(0, 50, n)).clip(0, 600)
    sys = (132 + 6 * instab + 0.3 * (age - 52) + rng.normal(0, 10, n)).clip(90, 210)
    mps = (8 - 1.5 * instab + rng.normal(0, 3, n)).clip(0, 30)
    jsm = rng.exponential(1 + np.maximum(0, instab) * 2, n).clip(0, 30)
    X = np.column_stack([m7, m30, tendance, cv, tir, hypo, hyper, hba1c_ecart, obs, oublis, act, sys, mps, jsm, age, type1])
    logit = (-1.3 + 1.4 * (m30 - 1.35) / 0.32 + 0.9 * tendance / 0.2 + 0.35 * (cv - 22) / 7 + 0.45 * hypo / 2
             + 0.5 * hyper - 1.4 * (obs - 0.86) / 0.1 * 0.5 + 0.25 * oublis - 0.004 * (act - 130)
             + 0.15 * jsm / 2 + 0.4 * type1 + rng.normal(0, 0.6, n))
    y = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return X, y, np.column_stack([sexe, age])


def entrainer(seed: int = 221) -> dict:
    X, y, groups = synthetic(seed=seed)
    Xtr, Xte, ytr, yte, gtr, gte = train_test_split(X, y, groups, test_size=0.25, random_state=seed, stratify=y)
    sc = StandardScaler().fit(Xtr)
    clf = LogisticRegression(C=1.0, max_iter=500, class_weight="balanced").fit(sc.transform(Xtr), ytr)
    proba = clf.predict_proba(sc.transform(Xte))[:, 1]
    pred_eleve = (proba >= SEUILS["eleve"]).astype(int)
    pred_modere = (proba >= SEUILS["modere"]).astype(int)
    equite = {}
    for nom, mask in {"femmes": gte[:, 0] == 1, "hommes": gte[:, 0] == 0, "moins_40": gte[:, 1] < 40,
                      "40_65": (gte[:, 1] >= 40) & (gte[:, 1] < 65), "65_plus": gte[:, 1] >= 65}.items():
        if yte[mask].sum() > 0:
            equite[nom] = {"rappel_modere": round(recall_score(yte[mask], pred_modere[mask]), 3), "n": int(mask.sum())}
    metriques = {
        "auc_roc": round(roc_auc_score(yte, proba), 3), "auc_pr": round(average_precision_score(yte, proba), 3),
        "brier": round(brier_score_loss(yte, proba), 3),
        "rappel_seuil_modere": round(recall_score(yte, pred_modere), 3), "rappel_seuil_eleve": round(recall_score(yte, pred_eleve), 3),
        "precision_seuil_eleve": round(precision_score(yte, pred_eleve, zero_division=0), 3),
        "prevalence": round(float(y.mean()), 3), "n_entrainement": int(len(ytr)), "n_test": int(len(yte)),
        "equite": equite, "donnees": "synthetiques",
    }
    params = {"features": NAMES, "means": sc.mean_.tolist(), "stds": sc.scale_.tolist(), "coefs": clf.coef_[0].tolist(),
              "intercept": float(clf.intercept_[0]), "seuils": SEUILS}
    return {"parametres": params, "metriques": metriques}


def enregistrer_modele(conn: Connection, resultat: dict, version: str = VERSION, activer: bool = True) -> dict:
    if activer:
        run(conn, "UPDATE modele_ml SET actif=false WHERE nom='risque_desequilibre' AND actif")
    return one(conn, """INSERT INTO modele_ml (nom, version, algorithme, parametres, metriques, actif, date_deploiement)
                        VALUES ('risque_desequilibre', :v, 'Régression logistique standardisée', CAST(:p AS JSONB), CAST(:m AS JSONB), :a, now())
                        ON CONFLICT (nom, version) DO UPDATE SET parametres=EXCLUDED.parametres, metriques=EXCLUDED.metriques,
                          actif=EXCLUDED.actif, date_deploiement=now()
                        RETURNING id_modele, nom, version, metriques""",
               v=version, p=json.dumps(resultat["parametres"]), m=json.dumps(resultat["metriques"]), a=activer)


def assurer_modele(conn: Connection) -> None:
    if not one(conn, "SELECT 1 AS x FROM modele_ml WHERE actif AND nom='risque_desequilibre'"):
        enregistrer_modele(conn, entrainer())
