"""Tâches planifiées (acteur « Système »). Chaque tâche est une fonction pure (conn) -> résultat, testable unitairement.
Transposables telles quelles en tâches Celery si la charge l'exige (revue [R33])."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import Connection

from app.core.config import settings
from app.db.session import all_, run
from app.services import alertes as eng
from app.services import ml
from app.services.notifications import TZ, dispatch_pending, notify
from app.services.traitements import generer_prises, marquer_oublis


def envoyer_notifications(conn: Connection) -> dict:
    return {"envoyees": dispatch_pending(conn)}


def escalader_alertes(conn: Connection) -> dict:
    """RG-15 / ALE-05 : alerte CRITIQUE non acquittée après 15 min → relance du patient puis SMS aux pros autorisés."""
    rows = all_(conn, """SELECT a.*, p.prenom || ' ' || p.nom AS nom FROM alerte a JOIN patient p USING (id_patient)
                         WHERE a.statut='OUVERTE' AND a.gravite='CRITIQUE' AND a.escaladee_le IS NULL
                           AND a.declenchee_le < now() - make_interval(mins => :m) FOR UPDATE OF a SKIP LOCKED""", m=settings.escalade_minutes)
    for a in rows:
        notify(conn, a["id_patient"], "ALERTE_RELANCE", "Rappel : alerte critique non acquittée", a["message"], gravite="CRITIQUE",
               alerte_id=a["id_alerte"], lien="/patient/alertes", cle=f"relance:{a['id_alerte']}")
        pros = eng.pros_autorises(conn, a["id_patient"], eng.PORTEE.get(a["indicateur"], "GLYCEMIE"))
        for pro in pros:
            notify(conn, pro["id_professionnel"], "ALERTE_ESCALADE", f"URGENT — {a['nom']}", a["message"], gravite="CRITIQUE",
                   alerte_id=a["id_alerte"], lien=f"/pro/patients/{a['id_patient']}", cle=f"escalade:{a['id_alerte']}:{pro['id_professionnel']}")
        run(conn, "UPDATE alerte SET escaladee_le=now(), relance_patient_le=now() WHERE id_alerte=:i", i=a["id_alerte"])
    return {"escaladees": len(rows)}


def traiter_prises(conn: Connection) -> dict:
    """RG-11 oublis automatiques + TRT-05 / NOT-01 rappels à l'heure puis relance à +30 min."""
    patients = marquer_oublis(conn, settings.prise_oubli_heures)
    for pid in patients:
        eng.evaluer_observance(conn, pid)
    a_rappeler = all_(conn, """SELECT pt.id_prise, pt.prevue_le, pr.id_patient, m.nom_commercial, lp.posologie, pt.rappel_envoye_le
        FROM prise_traitement pt JOIN ligne_prescription lp USING (id_ligne) JOIN medicament m USING (id_medicament)
        JOIN prescription pr USING (id_prescription)
        LEFT JOIN preference_notification pn ON pn.id_utilisateur = pr.id_patient
        WHERE pt.statut IS NULL AND coalesce(pn.rappels_traitement, true)
          AND ((pt.rappel_envoye_le IS NULL AND pt.prevue_le <= now() AND pt.prevue_le > now() - interval '1 hour')
            OR (pt.rappel_envoye_le IS NOT NULL AND pt.relance_envoyee_le IS NULL AND pt.prevue_le <= now() - interval '30 minutes'
                AND pt.prevue_le > now() - interval '3 hours'))""")
    for p in a_rappeler:
        relance = p["rappel_envoye_le"] is not None
        notify(conn, p["id_patient"], "RAPPEL_TRAITEMENT", ("Relance : " if relance else "") + f"prise de {p['nom_commercial']}",
               f"{p['posologie']} — prévue à {p['prevue_le'].astimezone(TZ):%H:%M}", lien="/patient/traitements", sms=True,
               cle=f"prise:{p['id_prise']}:{'relance' if relance else 'rappel'}")
        col = "relance_envoyee_le" if relance else "rappel_envoye_le"
        run(conn, f"UPDATE prise_traitement SET {col}=now() WHERE id_prise=:i", i=p["id_prise"])
    return {"oublis_patients": len(patients), "rappels": len(a_rappeler)}


def rappels_rdv(conn: Connection) -> dict:
    """RDV-02 / NOT-02 : rappels 24 h et 2 h avant un rendez-vous confirmé."""
    n = 0
    for col, delta, lib in (("rappel_24h_le", "24 hours", "demain"), ("rappel_2h_le", "2 hours", "dans 2 heures")):
        rows = all_(conn, f"""SELECT r.*, ps.prenom || ' ' || ps.nom AS pro, p.prenom || ' ' || p.nom AS patient FROM rendez_vous r
                              JOIN professionnel_sante ps USING (id_professionnel) JOIN patient p USING (id_patient)
                              WHERE r.statut='CONFIRME' AND r.{col} IS NULL AND r.debut > now() AND r.debut <= now() + interval '{delta}'""")
        for r in rows:
            quand = r["debut"].astimezone(TZ).strftime("%d/%m à %H:%M")
            notify(conn, r["id_patient"], "RAPPEL_RDV", f"Rendez-vous {lib}", f"Avec {r['pro']} le {quand}. {r['lieu_ou_lien'] or ''}",
                   lien="/patient/rendez-vous", sms=True, cle=f"rdv:{r['id_rdv']}:{col}")
            notify(conn, r["id_professionnel"], "RAPPEL_RDV", f"Rendez-vous {lib}", f"{r['patient']} le {quand}", lien="/pro/agenda",
                   sms=False, cle=f"rdv:{r['id_rdv']}:{col}:pro")
            run(conn, f"UPDATE rendez_vous SET {col}=now() WHERE id_rdv=:i", i=r["id_rdv"])
            n += 1
    return {"rappels": n}


def rappels_mesure(conn: Connection, maintenant: datetime | None = None) -> dict:
    """GLY-06 / NOT-03 : aucune glycémie saisie autour du créneau habituel → rappel (15 à 60 min après le créneau)."""
    t = (maintenant or datetime.now(TZ)).astimezone(TZ)
    rows = all_(conn, """SELECT pn.id_utilisateur, c AS creneau FROM preference_notification pn
                         JOIN patient p ON p.id_patient = pn.id_utilisateur JOIN utilisateur u ON u.id_utilisateur = p.id_patient
                         CROSS JOIN LATERAL unnest(pn.creneaux_mesure) c
                         WHERE pn.rappels_mesure AND u.statut='ACTIF'""")
    n = 0
    for r in rows:
        cr = datetime.combine(t.date(), r["creneau"], tzinfo=TZ)
        if not (cr + timedelta(minutes=15) <= t <= cr + timedelta(minutes=60)):
            continue
        deja = all_(conn, """SELECT 1 AS x FROM mesure_glycemie WHERE id_patient=:p AND NOT supprime
                             AND mesure_le BETWEEN :d AND :f LIMIT 1""", p=r["id_utilisateur"], d=cr - timedelta(hours=2), f=t)
        if deja:
            continue
        notify(conn, r["id_utilisateur"], "RAPPEL_MESURE", "Pensez à mesurer votre glycémie", f"Créneau habituel : {r['creneau']:%H:%M}",
               lien="/patient/mesures", cle=f"mesure:{r['id_utilisateur']}:{t.date()}:{r['creneau']}")
        n += 1
    return {"rappels": n}


def quotidien(conn: Connection) -> dict:
    """Tâche nocturne : prises à J+7, prescriptions échues, bilans (BIL-03/04), HbA1c (HBA-04), observance, IA."""
    out: dict = {}
    echues = all_(conn, "UPDATE prescription SET statut='CLOTUREE' WHERE statut='ACTIVE' AND date_fin < CURRENT_DATE RETURNING id_prescription")
    out["prescriptions_cloturees"] = len(echues)
    out["prises_generees"] = sum(generer_prises(conn, r["id_prescription"]) for r in
                                 all_(conn, "SELECT id_prescription FROM prescription WHERE statut='ACTIVE'"))
    patients = [r["id_patient"] for r in all_(conn, """SELECT p.id_patient FROM patient p JOIN utilisateur u ON u.id_utilisateur=p.id_patient
                                                       WHERE u.statut='ACTIF'""")]
    bil = hba = obs = pred = 0
    for pid in patients:
        bil += len(eng.evaluer_examens(conn, pid))
        obs += len(eng.evaluer_observance(conn, pid))
    # BIL-03 : rappel 30 jours avant l'échéance
    for r in all_(conn, """SELECT DISTINCT ON (id_patient, type_examen) id_patient, type_examen, prochaine_echeance FROM examen_complication
                           WHERE NOT supprime ORDER BY id_patient, type_examen, realise_le DESC"""):
        if r["prochaine_echeance"] and (r["prochaine_echeance"] - datetime.now(TZ).date()).days == 30:
            notify(conn, r["id_patient"], "RAPPEL_EXAMEN", f"{eng.EXAMENS[r['type_examen']]} dans 30 jours",
                   f"Échéance le {r['prochaine_echeance']:%d/%m/%Y}", lien="/patient/bilans", cle=f"examen:{r['id_patient']}:{r['type_examen']}:{r['prochaine_echeance']}")
            bil += 1
    # HBA-04 : rappel tous les 3 mois après le dernier résultat
    for r in all_(conn, """SELECT id_patient, max(prelevee_le) AS d FROM mesure_hba1c WHERE NOT supprime GROUP BY 1
                           HAVING max(prelevee_le) <= CURRENT_DATE - 91"""):
        notify(conn, r["id_patient"], "RAPPEL_HBA1C", "Contrôle d'HbA1c à prévoir", f"Dernier résultat le {r['d']:%d/%m/%Y}",
               lien="/patient/hba1c", cle=f"hba1c:{r['id_patient']}:{r['d']}")
        hba += 1
    for r in all_(conn, "SELECT id_patient FROM patient WHERE consentement_ia"):
        try:
            sp = conn.begin_nested()
            ml.predire(conn, r["id_patient"])
            sp.commit()
            pred += 1
        except (ml.PasAssezDeDonnees, PermissionError, LookupError):
            sp.rollback()
    out.update(bilans=bil, rappels_hba1c=hba, alertes_observance=obs, predictions=pred)
    return out
