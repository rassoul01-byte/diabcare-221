"""Génération des prises (RG-11), oubli automatique, versions de prescription."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from sqlalchemy import Connection

from app.core.audit import _default
from app.core.security import now
from app.db.session import all_, one, run
from app.services.notifications import TZ

HORIZON_JOURS = 7


def generer_prises(conn: Connection, id_prescription, jours: int = HORIZON_JOURS) -> int:
    """Crée les prises prévues de maintenant à J+jours (idempotent grâce à UNIQUE(id_ligne, prevue_le))."""
    pr = one(conn, "SELECT * FROM prescription WHERE id_prescription=:p", p=id_prescription)
    if not pr or pr["statut"] != "ACTIVE":
        return 0
    lignes = all_(conn, "SELECT * FROM ligne_prescription WHERE id_prescription=:p AND active", p=id_prescription)
    debut_fenetre = max(pr["date_debut"], datetime.now(TZ).date())
    fin_fenetre = datetime.now(TZ).date() + timedelta(days=jours)
    if pr["date_fin"]:
        fin_fenetre = min(fin_fenetre, pr["date_fin"])
    n = 0
    instant = now()
    for lg in lignes:
        fin_ligne = fin_fenetre
        if lg["duree_jours"]:
            fin_ligne = min(fin_ligne, pr["date_debut"] + timedelta(days=lg["duree_jours"] - 1))
        d: date = debut_fenetre
        while d <= fin_ligne:
            for h in lg["horaires"]:
                prevue = datetime.combine(d, h, tzinfo=TZ)
                if prevue >= instant:
                    n += run(conn, "INSERT INTO prise_traitement (id_ligne, prevue_le) VALUES (:l, :p) ON CONFLICT DO NOTHING",
                             l=lg["id_ligne"], p=prevue)
            d += timedelta(days=1)
    return n


def supprimer_prises_futures(conn: Connection, *, id_prescription=None, id_ligne=None) -> int:
    if id_ligne:
        return run(conn, "DELETE FROM prise_traitement WHERE id_ligne=:l AND statut IS NULL AND prevue_le > now()", l=id_ligne)
    return run(conn, """DELETE FROM prise_traitement WHERE statut IS NULL AND prevue_le > now()
                        AND id_ligne IN (SELECT id_ligne FROM ligne_prescription WHERE id_prescription=:p)""", p=id_prescription)


def snapshot(conn: Connection, id_prescription, auteur) -> None:
    pr = one(conn, "SELECT * FROM prescription WHERE id_prescription=:p", p=id_prescription)
    lignes = all_(conn, """SELECT lp.*, m.nom_commercial, m.dci, m.dosage FROM ligne_prescription lp JOIN medicament m USING (id_medicament)
                           WHERE id_prescription=:p AND lp.active ORDER BY m.nom_commercial""", p=id_prescription)
    contenu = json.dumps({"prescription": pr, "lignes": lignes}, default=_default, ensure_ascii=False)
    run(conn, """INSERT INTO prescription_version (id_prescription, version, contenu, auteur)
                 VALUES (:p, :v, CAST(:c AS JSONB), :a)""", p=id_prescription, v=pr["version"], c=contenu, a=auteur)


def marquer_oublis(conn: Connection, heures: int = 6) -> list:
    """RG-11 / TRT-03 : prise non déclarée → OUBLIEE après min(6 h, intervalle entre deux prises) [R28]."""
    rows = all_(conn, """UPDATE prise_traitement pt SET statut='OUBLIEE', automatique=true
                         FROM ligne_prescription lp, prescription pr
                         WHERE lp.id_ligne = pt.id_ligne AND pr.id_prescription = lp.id_prescription AND pt.statut IS NULL
                           AND pt.prevue_le < now() - LEAST(make_interval(hours => :h), make_interval(mins => 1440 / lp.frequence_par_jour))
                         RETURNING pr.id_patient""", h=heures)
    return sorted({r["id_patient"] for r in rows}, key=str)
