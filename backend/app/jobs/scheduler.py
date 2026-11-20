"""Planificateur intégré (APScheduler). Chaque exécution est tracée dans execution_tache (supervision)."""
from __future__ import annotations

import json
import logging
import time

from apscheduler.schedulers.background import BackgroundScheduler

from app.db.session import engine, run
from app.jobs import taches

log = logging.getLogger("diabcare.jobs")


def executer(nom: str, fn) -> dict | None:
    t0 = time.perf_counter()
    try:
        with engine.begin() as conn:
            res = fn(conn)
        err = None
    except Exception as e:  # noqa: BLE001
        log.exception("tâche %s en échec", nom)
        res, err = None, str(e)[:1000]
    with engine.begin() as conn:
        run(conn, """INSERT INTO execution_tache (nom, derniere_le, duree_ms, resultat, erreur) VALUES (:n, now(), :d, CAST(:r AS JSONB), :e)
                     ON CONFLICT (nom) DO UPDATE SET derniere_le=now(), duree_ms=EXCLUDED.duree_ms, resultat=EXCLUDED.resultat, erreur=EXCLUDED.erreur""",
            n=nom, d=int((time.perf_counter() - t0) * 1000), r=json.dumps(res, default=str), e=err)
    return res


def start_scheduler() -> BackgroundScheduler:
    from app.services.ml_training import assurer_modele
    with engine.begin() as conn:
        assurer_modele(conn)
    s = BackgroundScheduler(timezone="Africa/Dakar", job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 120})
    s.add_job(executer, "interval", minutes=1, args=["notifications", taches.envoyer_notifications], id="notifications")
    s.add_job(executer, "interval", minutes=1, args=["escalade", taches.escalader_alertes], id="escalade")
    s.add_job(executer, "interval", minutes=5, args=["prises", taches.traiter_prises], id="prises")
    s.add_job(executer, "interval", minutes=10, args=["rappels_rdv", taches.rappels_rdv], id="rdv")
    s.add_job(executer, "interval", minutes=15, args=["rappels_mesure", taches.rappels_mesure], id="mesure")
    s.add_job(executer, "cron", hour=2, minute=0, args=["quotidien", taches.quotidien], id="quotidien")
    s.start()
    log.info("planificateur démarré")
    return s
