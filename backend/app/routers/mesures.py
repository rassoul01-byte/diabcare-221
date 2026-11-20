"""GLY, TEN, POI, HBA, INS, BIL, ALI, ACT : saisie, historique paginé, modification tracée, suppression logique, statistiques."""
import statistics
from datetime import date, timedelta

from fastapi import APIRouter, Query
from app.core.audit import audit
from app.core.deps import DB, PatientOrPro, ensure_access
from app.core.errors import Forbidden, NotFound
from app.db.session import all_, one, run, scalar
from app.services.mesures import TYPES, TypeMesure, _check_ligne, enregistrer

router = APIRouter(tags=["Mesures"])


def _serialize_alerts(alerts: list) -> list[dict]:
    return [{"id_alerte": a["id_alerte"], "gravite": a["gravite"], "message": a["message"]} for a in alerts]


def _make(t: TypeMesure) -> None:
    Model = t.model

    @router.get(f"/patients/{{patient_id}}/{t.key}", summary=f"Historique — {t.libelle}", name=f"list_{t.key}")
    def lister(patient_id: str, db: DB, user: PatientOrPro, debut: date | None = None, fin: date | None = None,
               filtre: str | None = Query(default=None, description=f"Filtre sur {t.filtre}"),
               page: int = Query(1, ge=1), taille: int = Query(50, ge=1, le=500), ordre: str = Query("desc", pattern="^(asc|desc)$")):
        ensure_access(db, user, patient_id, t.portee)
        where = [f"id_patient = :p", "NOT supprime"]
        params: dict = {"p": patient_id, "lim": taille, "off": (page - 1) * taille}
        if debut:
            where.append(f"{t.date_col} >= :debut")
            params["debut"] = debut
        if fin:
            where.append(f"{t.date_col} < CAST(:fin AS date) + 1")
            params["fin"] = fin
        if filtre and t.filtre:
            where.append(f"{t.filtre}::text = :f")
            params["f"] = filtre
        w = " AND ".join(where)
        total = scalar(db, f"SELECT count(*) FROM {t.table} WHERE {w}", **params)
        items = all_(db, f"SELECT * FROM {t.table} WHERE {w} ORDER BY {t.date_col} {ordre}, created_at {ordre} LIMIT :lim OFFSET :off", **params)
        return {"items": items, "total": total, "page": page, "taille": taille}

    @router.post(f"/patients/{{patient_id}}/{t.key}", status_code=201, summary=f"Ajouter — {t.libelle}", name=f"add_{t.key}")
    def ajouter(patient_id: str, body: Model, db: DB, user: PatientOrPro):  # type: ignore[valid-type]
        if user.is_pro:
            if not t.pro_write:
                raise Forbidden(f"La saisie de {t.libelle} est réservée au patient")
            ensure_access(db, user, patient_id, t.portee, write=True)
        else:
            ensure_access(db, user, patient_id, t.portee)
        row, created, alerts = enregistrer(db, t, patient_id, body, auteur_id=user.id, ip=user.ip, pro_id=user.id if user.is_pro else None)
        return {**row, "doublon": not created, "alertes": _serialize_alerts(alerts)}

    @router.put(f"/{t.key}/{{mesure_id}}", summary=f"Modifier — {t.libelle}", name=f"edit_{t.key}")
    def modifier(mesure_id: str, body: Model, db: DB, user: PatientOrPro):  # type: ignore[valid-type]
        avant = one(db, f"SELECT * FROM {t.table} WHERE {t.pk}=:i AND NOT supprime FOR UPDATE", i=mesure_id)
        if not avant:
            raise NotFound("Mesure")
        if user.is_pro:
            if not t.pro_edit:
                raise Forbidden("Seul le patient peut modifier cette mesure")
            ensure_access(db, user, str(avant["id_patient"]), t.portee, write=True)
        elif str(avant["id_patient"]) != user.id:
            raise Forbidden()
        data = body.to_db()  # type: ignore[attr-defined]
        if t.key == "insuline":
            _check_ligne(db, avant["id_patient"], data.get("id_ligne"))
        sets = ", ".join(f"{k}=:{k}" for k in data)
        row = one(db, f"UPDATE {t.table} SET {sets} WHERE {t.pk}=:i RETURNING *", **data, i=mesure_id)
        audit(db, "MODIFICATION_MESURE", user_id=user.id, entite=t.table, id_entite=mesure_id, patient=avant["id_patient"],
              details={"avant": {k: avant.get(k) for k in data}, "apres": data}, ip=user.ip)
        alerts = t.evaluate(db, avant["id_patient"], row) if t.evaluate else []
        return {**row, "alertes": _serialize_alerts(alerts)}

    @router.delete(f"/{t.key}/{{mesure_id}}", status_code=204, summary=f"Supprimer (logique) — {t.libelle}", name=f"del_{t.key}")
    def supprimer(mesure_id: str, db: DB, user: PatientOrPro):
        avant = one(db, f"SELECT * FROM {t.table} WHERE {t.pk}=:i AND NOT supprime", i=mesure_id)
        if not avant:
            raise NotFound("Mesure")
        if user.is_pro:
            if not t.pro_edit:
                raise Forbidden("Seul le patient peut supprimer cette mesure")
            ensure_access(db, user, str(avant["id_patient"]), t.portee, write=True)
        elif str(avant["id_patient"]) != user.id:
            raise Forbidden()
        run(db, f"UPDATE {t.table} SET supprime=true WHERE {t.pk}=:i", i=mesure_id)  # RG-08
        audit(db, "SUPPRESSION_MESURE", user_id=user.id, entite=t.table, id_entite=mesure_id, patient=avant["id_patient"],
              details={"avant": avant}, ip=user.ip)


for _t in TYPES.values():
    _make(_t)


# ====================================================================== statistiques
def _r(v, n=2):
    return None if v is None else round(float(v), n)


@router.get("/patients/{patient_id}/glycemies/stats", summary="GLY-04 Statistiques glycémiques")
def stats_glycemie(patient_id: str, db: DB, user: PatientOrPro, jours: int = Query(30, ge=1, le=365)):
    ensure_access(db, user, patient_id, "GLYCEMIE")
    p = one(db, "SELECT glycemie_cible_min AS mi, glycemie_cible_max AS ma FROM patient WHERE id_patient=:p", p=patient_id)
    if not p:
        raise NotFound("Patient")
    mi, ma = float(p["mi"]), float(p["ma"])
    rows = all_(db, """SELECT valeur_g_l, contexte, mesure_le FROM mesure_glycemie WHERE id_patient=:p AND NOT supprime
                       AND mesure_le >= now() - make_interval(days => :j) ORDER BY mesure_le""", p=patient_id, j=jours)
    vals = [float(r["valeur_g_l"]) for r in rows]
    base = {"jours": jours, "nb_mesures": len(vals), "cible_min": mi, "cible_max": ma}
    if not vals:
        return {**base, "moyenne": None, "tir": None, "serie": [], "par_contexte": [], "repartition": None}
    moy = statistics.fmean(vals)
    sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
    dans = sum(mi <= v <= ma for v in vals)
    bas = sum(v < mi for v in vals)
    haut = sum(v > ma for v in vals)
    par_ctx: dict[str, list[float]] = {}
    for r in rows:
        par_ctx.setdefault(r["contexte"], []).append(float(r["valeur_g_l"]))
    # séries journalières + moyennes glissantes 7 / 30 j
    par_jour: dict[date, list[float]] = {}
    for r in rows:
        par_jour.setdefault(r["mesure_le"].date(), []).append(float(r["valeur_g_l"]))
    serie = []
    for d in sorted(par_jour):
        w7 = [float(r["valeur_g_l"]) for r in rows if d - timedelta(days=6) <= r["mesure_le"].date() <= d]
        w30 = [float(r["valeur_g_l"]) for r in rows if d - timedelta(days=29) <= r["mesure_le"].date() <= d]
        serie.append({"date": d, "moyenne": _r(statistics.fmean(par_jour[d])), "min": min(par_jour[d]), "max": max(par_jour[d]),
                      "moyenne_7j": _r(statistics.fmean(w7)), "moyenne_30j": _r(statistics.fmean(w30))})
    return {**base, "moyenne": _r(moy), "ecart_type": _r(sd), "cv_pct": _r(sd / moy * 100, 1) if moy else None,
            "min": min(vals), "max": max(vals), "tir": _r(dans / len(vals) * 100, 1),
            "repartition": {"bas": _r(bas / len(vals) * 100, 1), "cible": _r(dans / len(vals) * 100, 1), "haut": _r(haut / len(vals) * 100, 1)},
            "nb_hypo": bas, "nb_hyper": haut,
            # HbA1c estimée (formule ADAG) — indicative
            "hba1c_estimee": _r((moy * 100 + 46.7) / 28.7, 1),
            "par_contexte": [{"contexte": k, "moyenne": _r(statistics.fmean(v)), "nb": len(v)} for k, v in par_ctx.items()],
            "mesures": [{"le": r["mesure_le"], "valeur": float(r["valeur_g_l"]), "contexte": r["contexte"]} for r in rows[-500:]],
            "serie": serie}


@router.get("/patients/{patient_id}/tensions/stats", summary="TEN-02 Moyennes hebdomadaires")
def stats_tension(patient_id: str, db: DB, user: PatientOrPro, semaines: int = Query(12, ge=1, le=104)):
    ensure_access(db, user, patient_id, "TENSION")
    hebdo = all_(db, """SELECT date_trunc('week', mesure_le)::date AS semaine, round(avg(systolique)) AS systolique,
                        round(avg(diastolique)) AS diastolique, round(avg(frequence_cardiaque)) AS frequence, count(*) AS nb
                        FROM mesure_tension WHERE id_patient=:p AND NOT supprime AND mesure_le >= now() - make_interval(weeks => :s)
                        GROUP BY 1 ORDER BY 1""", p=patient_id, s=semaines)
    derniere = one(db, "SELECT * FROM mesure_tension WHERE id_patient=:p AND NOT supprime ORDER BY mesure_le DESC LIMIT 1", p=patient_id)
    nb_elevees = scalar(db, """SELECT count(*) FROM mesure_tension WHERE id_patient=:p AND NOT supprime AND mesure_le >= now() - interval '30 days'
                               AND (systolique >= 140 OR diastolique >= 90)""", p=patient_id)
    return {"hebdo": hebdo, "derniere": derniere, "nb_elevees_30j": nb_elevees}


def _variation(db, patient_id, jours) -> float | None:
    r = one(db, """WITH last AS (SELECT poids_kg, mesure_le FROM mesure_poids WHERE id_patient=:p AND NOT supprime ORDER BY mesure_le DESC LIMIT 1)
                   SELECT (SELECT poids_kg FROM last) AS cur,
                          (SELECT poids_kg FROM mesure_poids WHERE id_patient=:p AND NOT supprime
                             AND mesure_le >= (SELECT mesure_le FROM last) - make_interval(days => :j) ORDER BY mesure_le LIMIT 1) AS ref""",
            p=patient_id, j=jours)
    if not r or not r["cur"] or not r["ref"]:
        return None
    return round((float(r["cur"]) - float(r["ref"])) / float(r["ref"]) * 100, 1)


@router.get("/patients/{patient_id}/poids/stats", summary="POI-02 Évolution et IMC")
def stats_poids(patient_id: str, db: DB, user: PatientOrPro):
    ensure_access(db, user, patient_id, "POIDS")
    p = one(db, "SELECT taille_cm, date_part('year', age(date_naissance))::int AS age FROM patient WHERE id_patient=:p", p=patient_id)
    last = one(db, "SELECT poids_kg, mesure_le FROM mesure_poids WHERE id_patient=:p AND NOT supprime ORDER BY mesure_le DESC LIMIT 1", p=patient_id)
    imc = None
    if last and p and p["taille_cm"] and p["age"] >= 18:  # [R32] IMC adulte uniquement
        imc = round(float(last["poids_kg"]) / (float(p["taille_cm"]) / 100) ** 2, 1)
    cat = None
    if imc:
        cat = "Maigreur" if imc < 18.5 else "Normal" if imc < 25 else "Surpoids" if imc < 30 else "Obésité"
    serie = all_(db, "SELECT poids_kg, mesure_le FROM mesure_poids WHERE id_patient=:p AND NOT supprime AND mesure_le >= now() - interval '365 days' ORDER BY mesure_le", p=patient_id)
    return {"dernier": last, "imc": imc, "categorie_imc": cat, "variation_30j_pct": _variation(db, patient_id, 30),
            "variation_90j_pct": _variation(db, patient_id, 90), "serie": serie}


@router.get("/patients/{patient_id}/activites/stats", summary="ACT-02 Volume hebdomadaire vs 150 min")
def stats_activite(patient_id: str, db: DB, user: PatientOrPro, semaines: int = Query(8, ge=1, le=52)):
    ensure_access(db, user, patient_id, "ACTIVITE")
    hebdo = all_(db, """SELECT date_trunc('week', realisee_le)::date AS semaine, sum(duree_min)::int AS minutes, count(*) AS nb
                        FROM activite_physique WHERE id_patient=:p AND NOT supprime AND realisee_le >= date_trunc('week', now()) - make_interval(weeks => :s - 1)
                        GROUP BY 1 ORDER BY 1""", p=patient_id, s=semaines)
    cette = scalar(db, "SELECT coalesce(sum(duree_min),0) FROM activite_physique WHERE id_patient=:p AND NOT supprime AND realisee_le >= date_trunc('week', now())", p=patient_id)
    return {"recommandation_min": 150, "semaine_en_cours_min": int(cette), "progression_pct": min(100, round(int(cette) / 150 * 100)), "hebdo": hebdo}


@router.get("/patients/{patient_id}/hba1c/stats", summary="HBA-02 Évolution et corrélation avec la glycémie moyenne")
def stats_hba1c(patient_id: str, db: DB, user: PatientOrPro, mois: int = Query(24, ge=3, le=120)):
    ensure_access(db, user, patient_id, "HBA1C")
    obj = scalar(db, "SELECT hba1c_objectif FROM patient WHERE id_patient=:p", p=patient_id)
    serie = all_(db, """SELECT h.id_mesure, h.valeur_pct, h.prelevee_le, h.laboratoire, h.source,
                        (SELECT round(avg(g.valeur_g_l), 2) FROM mesure_glycemie g WHERE g.id_patient=h.id_patient AND NOT g.supprime
                           AND g.mesure_le BETWEEN h.prelevee_le - interval '90 days' AND h.prelevee_le + interval '1 day') AS glycemie_moyenne_90j
                        FROM mesure_hba1c h WHERE h.id_patient=:p AND NOT h.supprime AND h.prelevee_le >= CURRENT_DATE - make_interval(months => :m)
                        ORDER BY h.prelevee_le""", p=patient_id, m=mois)
    dernier = serie[-1] if serie else None
    prochain = (dernier["prelevee_le"] + timedelta(days=91)) if dernier else None
    return {"objectif": obj, "dernier": dernier, "serie": serie, "prochain_controle": prochain,
            "en_retard": bool(prochain and prochain < date.today()),
            "ecart_objectif": _r(float(dernier["valeur_pct"]) - float(obj), 1) if dernier else None}


@router.get("/patients/{patient_id}/examens/calendrier", summary="BIL-02 Calendrier des examens")
def calendrier_examens(patient_id: str, db: DB, user: PatientOrPro):
    ensure_access(db, user, patient_id, "BILAN")
    from app.services.alertes import EXAMENS
    derniers = {r["type_examen"]: r for r in all_(db, """SELECT DISTINCT ON (type_examen) type_examen, realise_le, prochaine_echeance, resultat
        FROM examen_complication WHERE id_patient=:p AND NOT supprime ORDER BY type_examen, realise_le DESC""", p=patient_id)}
    out = []
    for code, lib in EXAMENS.items():
        if code == "AUTRE" and code not in derniers:
            continue
        d = derniers.get(code)
        ech = d and d["prochaine_echeance"]
        statut = "JAMAIS" if not d else "EN_RETARD" if ech and ech < date.today() else "BIENTOT" if ech and ech <= date.today() + timedelta(days=30) else "A_JOUR"
        out.append({"type_examen": code, "libelle": lib, "dernier": d and d["realise_le"], "prochaine_echeance": ech,
                    "resultat": d and d["resultat"], "statut": statut})
    return out


@router.get("/patients/{patient_id}/insuline/stats", summary="INS-02 Doses et glycémie associée")
def stats_insuline(patient_id: str, db: DB, user: PatientOrPro, jours: int = Query(30, ge=1, le=365)):
    ensure_access(db, user, patient_id, "INSULINE")
    par_jour = all_(db, """SELECT injectee_le::date AS jour, type_insuline, sum(unites) AS unites FROM dose_insuline
                           WHERE id_patient=:p AND NOT supprime AND injectee_le >= now() - make_interval(days => :j)
                           GROUP BY 1, 2 ORDER BY 1""", p=patient_id, j=jours)
    moyenne = scalar(db, """SELECT round(avg(t), 1) FROM (SELECT sum(unites) t FROM dose_insuline WHERE id_patient=:p AND NOT supprime
                            AND injectee_le >= now() - make_interval(days => :j) GROUP BY injectee_le::date) x""", p=patient_id, j=jours)
    return {"par_jour": par_jour, "dose_quotidienne_moyenne": moyenne}


@router.get("/patients/{patient_id}/repas/stats", summary="ALI : glucides et régularité")
def stats_repas(patient_id: str, db: DB, user: PatientOrPro, jours: int = Query(14, ge=1, le=365)):
    ensure_access(db, user, patient_id, "ALIMENTATION")
    r = one(db, """SELECT round(avg(g), 0) AS glucides_jour, round(avg(n), 1) AS repas_jour FROM (
                    SELECT repas_le::date d, sum(glucides_estimes_g) g, count(*) n FROM repas WHERE id_patient=:p AND NOT supprime
                    AND repas_le >= now() - make_interval(days => :j) GROUP BY 1) x""", p=patient_id, j=jours)
    par_type = all_(db, """SELECT type_repas, count(*) AS nb, round(avg(glucides_estimes_g), 0) AS glucides FROM repas
                           WHERE id_patient=:p AND NOT supprime AND repas_le >= now() - make_interval(days => :j) GROUP BY 1""", p=patient_id, j=jours)
    return {**(r or {}), "par_type": par_type}

