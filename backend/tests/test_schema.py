"""Tests des contraintes et triggers de la base (vérifie les corrections de la revue)."""
from __future__ import annotations

import uuid

import psycopg
import pytest

from app.db.migrate import to_psycopg_url


@pytest.fixture()
def cx(db_url):
    with psycopg.connect(to_psycopg_url(db_url)) as conn:
        yield conn
        conn.rollback()


def _user(cx, role="PATIENT", email=None):
    return cx.execute(
        "INSERT INTO utilisateur (email, mot_de_passe_hash, role, statut) VALUES (%s,'x',%s,'ACTIF') RETURNING id_utilisateur",
        (email or f"{role.lower()}-{uuid.uuid4().hex}@t.sn", role),
    ).fetchone()[0]


def _patient(cx):
    uid = _user(cx, "PATIENT")
    cx.execute("INSERT INTO patient (id_patient, nom, prenom, date_naissance, sexe, type_diabete) VALUES (%s,'Diop','Awa','1980-01-01','F','TYPE_2')", (uid,))
    return uid


def _pro(cx, categorie="MEDECIN", valide=True):
    uid = _user(cx, "PROFESSIONNEL")
    cx.execute("INSERT INTO professionnel_sante (id_professionnel, nom, prenom, categorie, specialite, numero_ordre, valide) VALUES (%s,'Fall','Moussa',%s,'Diabéto',%s,%s)",
               (uid, categorie, str(uid)[:12], valide))
    return uid


def _fails(cx, sql, params=()):
    cx.execute("SAVEPOINT s")
    with pytest.raises(psycopg.Error):
        cx.execute(sql, params)
    cx.execute("ROLLBACK TO SAVEPOINT s")


def test_reference_data(cx):
    assert cx.execute("SELECT count(*) FROM regle_alerte").fetchone()[0] == 11
    assert cx.execute("SELECT count(*) FROM regle_alerte_version").fetchone()[0] >= 11
    assert cx.execute("SELECT count(*) FROM medicament WHERE est_insuline").fetchone()[0] == 5


def test_glycemie_bornes(cx):
    p = _patient(cx)
    _fails(cx, "INSERT INTO mesure_glycemie (id_patient, valeur_g_l, mesure_le) VALUES (%s, 0.1, now())", (p,))
    _fails(cx, "INSERT INTO mesure_glycemie (id_patient, valeur_g_l, mesure_le) VALUES (%s, 6.5, now())", (p,))
    cx.execute("INSERT INTO mesure_glycemie (id_patient, valeur_g_l, mesure_le) VALUES (%s, 1.05, now())", (p,))


def test_tension_systolique_sup_diastolique(cx):
    p = _patient(cx)
    _fails(cx, "INSERT INTO mesure_tension (id_patient, systolique, diastolique, mesure_le) VALUES (%s, 80, 90, now())", (p,))


def test_un_seul_suivi_actif(cx):
    p, s = _patient(cx), _pro(cx)
    cx.execute("INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, statut) VALUES (%s,%s,'PATIENT','ACTIF')", (p, s))
    _fails(cx, "INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur) VALUES (%s,%s,'PATIENT')", (p, s))


def test_prescripteur_infirmier_refuse(cx):
    p, inf = _patient(cx), _pro(cx, "INFIRMIER")
    cx.execute("INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, statut) VALUES (%s,%s,'PATIENT','ACTIF')", (p, inf))
    _fails(cx, "INSERT INTO prescription (id_patient, id_professionnel, date_debut) VALUES (%s,%s,CURRENT_DATE)", (p, inf))


def test_prescription_sans_suivi_refusee(cx):
    p, med = _patient(cx), _pro(cx)
    _fails(cx, "INSERT INTO prescription (id_patient, id_professionnel, date_debut) VALUES (%s,%s,CURRENT_DATE)", (p, med))
    cx.execute("INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, statut) VALUES (%s,%s,'PATIENT','ACTIF')", (p, med))
    cx.execute("INSERT INTO prescription (id_patient, id_professionnel, date_debut) VALUES (%s,%s,CURRENT_DATE)", (p, med))


def test_audit_immuable(cx):
    aid = cx.execute("INSERT INTO journal_audit (action) VALUES ('TEST') RETURNING id_audit").fetchone()[0]
    _fails(cx, "UPDATE journal_audit SET action='X' WHERE id_audit=%s", (aid,))
    _fails(cx, "DELETE FROM journal_audit WHERE id_audit=%s", (aid,))


def test_historique_consentement_conserve(cx):
    """[R3] retrait puis ré-octroi : deux lignes, l'historique est conservé."""
    p, s = _patient(cx), _pro(cx)
    cx.execute("INSERT INTO consentement (id_patient, id_professionnel, portee) VALUES (%s,%s,'GLYCEMIE')", (p, s))
    _fails(cx, "INSERT INTO consentement (id_patient, id_professionnel, portee) VALUES (%s,%s,'GLYCEMIE')", (p, s))
    cx.execute("UPDATE consentement SET date_retrait = now() WHERE id_patient=%s", (p,))
    cx.execute("INSERT INTO consentement (id_patient, id_professionnel, portee) VALUES (%s,%s,'GLYCEMIE')", (p, s))
    assert cx.execute("SELECT count(*) FROM consentement WHERE id_patient=%s", (p,)).fetchone()[0] == 2


def test_fin_suivi_retire_consentements(cx):
    """[R25]"""
    p, s = _patient(cx), _pro(cx)
    sid = cx.execute("INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, statut) VALUES (%s,%s,'PATIENT','ACTIF') RETURNING id_suivi", (p, s)).fetchone()[0]
    cx.execute("INSERT INTO consentement (id_patient, id_professionnel, portee) VALUES (%s,%s,'GLYCEMIE')", (p, s))
    assert cx.execute("SELECT count(*) FROM v_acces_autorises WHERE id_patient=%s", (p,)).fetchone()[0] == 1
    cx.execute("UPDATE suivi_patient SET statut='TERMINE' WHERE id_suivi=%s", (sid,))
    assert cx.execute("SELECT count(*) FROM consentement WHERE id_patient=%s AND date_retrait IS NULL", (p,)).fetchone()[0] == 0
    assert cx.execute("SELECT count(*) FROM v_acces_autorises WHERE id_patient=%s", (p,)).fetchone()[0] == 0


def test_rdv_chevauchement_confirme(cx):
    """[R7] RG-13 en base."""
    p, s = _patient(cx), _pro(cx)
    cx.execute("INSERT INTO rendez_vous (id_patient, id_professionnel, propose_par, debut, fin, statut) VALUES (%s,%s,'PATIENT', '2030-01-01 10:00+00','2030-01-01 10:30+00','CONFIRME')", (p, s))
    # un PROPOSE qui chevauche est permis
    cx.execute("INSERT INTO rendez_vous (id_patient, id_professionnel, propose_par, debut, fin) VALUES (%s,%s,'PATIENT', '2030-01-01 10:15+00','2030-01-01 10:45+00')", (p, s))
    _fails(cx, "INSERT INTO rendez_vous (id_patient, id_professionnel, propose_par, debut, fin, statut) VALUES (%s,%s,'PATIENT', '2030-01-01 10:15+00','2030-01-01 10:45+00','CONFIRME')", (p, s))


def test_horaires_coherents_avec_frequence(cx):
    p, s = _patient(cx), _pro(cx)
    cx.execute("INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, statut) VALUES (%s,%s,'PATIENT','ACTIF')", (p, s))
    pr = cx.execute("INSERT INTO prescription (id_patient, id_professionnel, date_debut) VALUES (%s,%s,CURRENT_DATE) RETURNING id_prescription", (p, s)).fetchone()[0]
    med = cx.execute("SELECT id_medicament FROM medicament LIMIT 1").fetchone()[0]
    _fails(cx, "INSERT INTO ligne_prescription (id_prescription, id_medicament, posologie, frequence_par_jour, horaires) VALUES (%s,%s,'1 cp',2,'{08:00}')", (pr, med))
    cx.execute("INSERT INTO ligne_prescription (id_prescription, id_medicament, posologie, frequence_par_jour, horaires) VALUES (%s,%s,'1 cp',2,'{08:00,20:00}')", (pr, med))


def test_regle_versionnee(cx):
    rid, v = cx.execute("SELECT id_regle, version FROM regle_alerte WHERE code='GLY_HYPO'").fetchone()
    cx.execute("UPDATE regle_alerte SET seuil = 0.72 WHERE id_regle=%s", (rid,))
    assert cx.execute("SELECT version FROM regle_alerte WHERE id_regle=%s", (rid,)).fetchone()[0] == v + 1
    assert cx.execute("SELECT count(*) FROM regle_alerte_version WHERE id_regle=%s", (rid,)).fetchone()[0] == 2
