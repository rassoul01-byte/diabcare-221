from __future__ import annotations

import random
import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import text

from app.db.session import engine
from app.jobs import taches
from app.services.ml_training import assurer_modele
from tests.helpers import link, new_patient, new_pro
from tests.test_mesures_acces import NOW, gly


def _med(client, h, insuline=False):
    meds = client.get("/api/v1/medicaments", headers=h).json()
    return next(m for m in meds if m["est_insuline"] == insuline)["id_medicament"]


def _presc(client, pid, hp, h_any, **kw):
    body = {"date_debut": date.today().isoformat(), "date_fin": (date.today() + timedelta(days=30)).isoformat(),
            "lignes": [{"id_medicament": _med(client, h_any), "posologie": "1 comprimé", "frequence_par_jour": 2, "horaires": ["08:00", "20:00"]}], **kw}
    return client.post(f"/api/v1/patients/{pid}/prescriptions", json=body, headers=hp)


# ---------------------------------------------------------------- prescriptions
def test_infirmier_ne_prescrit_pas(client):
    pid, h = new_patient(client)
    inf, hi = new_pro(client, "INFIRMIER")
    link(client, h, inf, hi, portees=("TRAITEMENTS",))
    assert _presc(client, pid, hi, h).status_code == 403


def test_prescription_sans_suivi(client):
    pid, h = new_patient(client)
    _, hm = new_pro(client)
    assert _presc(client, pid, hm, h).status_code == 403


def test_prescription_regles_rg10(client):
    pid, h = new_patient(client)
    med, hm = new_pro(client)
    link(client, h, med, hm, portees=("TRAITEMENTS",))
    assert _presc(client, pid, hm, h, lignes=[]).status_code == 422
    r = _presc(client, pid, hm, h, date_fin=(date.today() - timedelta(days=1)).isoformat())
    assert r.status_code == 422
    r = _presc(client, pid, hm, h, lignes=[{"id_medicament": _med(client, h), "posologie": "1", "frequence_par_jour": 2, "horaires": ["08:00"]}])
    assert r.status_code == 422
    # insuline sans dose -> refus (INS-03)
    r = _presc(client, pid, hm, h, lignes=[{"id_medicament": _med(client, h, True), "posologie": "10 UI", "frequence_par_jour": 1, "horaires": ["21:00"]}])
    assert r.status_code == 422


def test_cycle_prescription_prises_observance(client):
    pid, h = new_patient(client)
    med, hm = new_pro(client)
    link(client, h, med, hm, portees=("TRAITEMENTS",))
    r = _presc(client, pid, hm, h)
    assert r.status_code == 201, r.text
    pr = r.json()
    with engine.connect() as c:
        n = c.execute(text("SELECT count(*) FROM prise_traitement pt JOIN ligne_prescription USING (id_ligne) WHERE id_prescription=:p"),
                      {"p": pr["id_prescription"]}).scalar()
    assert 13 <= n <= 16  # 7 jours × 2 prises (moins celles déjà passées aujourd'hui)
    # simulation de 10 prises passées : 6 prises, 4 oublis
    lid = pr["lignes"][0]["id_ligne"]
    with engine.begin() as c:
        for i in range(10):
            c.execute(text("INSERT INTO prise_traitement (id_ligne, prevue_le) VALUES (:l, now() - make_interval(hours => :h))"),
                      {"l": lid, "h": 7 + i * 12})
    with engine.begin() as c:
        taches.traiter_prises(c)
    ids = client.get(f"/api/v1/patients/{pid}/prises", headers=h).json()
    passees = [p for p in ids if p["statut"] == "OUBLIEE"]
    assert len(passees) == 10 and all(p["automatique"] for p in passees)
    # le patient corrige 6 prises (déclaration a posteriori)
    for p in passees[:6]:
        rr = client.post(f"/api/v1/prises/{p['id_prise']}/declaration", json={"statut": "PRISE"}, headers=h)
        assert rr.status_code == 200 and rr.json()["statut"] == "RETARDEE"  # > 2 h après l'heure prévue
    obs = client.get(f"/api/v1/patients/{pid}/observance", headers=h).json()
    assert obs["30j"]["taux"] == 0.6
    al = client.get("/api/v1/alertes", headers=h).json()["items"]
    assert any(a["indicateur"] == "observance" for a in al)
    # le pro voit les traitements avec consentement
    assert client.get(f"/api/v1/patients/{pid}/traitements", headers=hm).status_code == 200
    # modification versionnée
    body = {"date_debut": date.today().isoformat(), "lignes": [{"id_ligne": lid, "id_medicament": pr["lignes"][0]["id_medicament"],
            "posologie": "2 comprimés", "frequence_par_jour": 3, "horaires": ["08:00", "13:00", "20:00"]}]}
    m = client.put(f"/api/v1/prescriptions/{pr['id_prescription']}", json=body, headers=hm)
    assert m.status_code == 200 and m.json()["version"] == 2
    assert len(client.get(f"/api/v1/prescriptions/{pr['id_prescription']}/versions", headers=hm).json()) == 2
    # un autre médecin ne peut pas modifier
    med2, hm2 = new_pro(client)
    assert client.put(f"/api/v1/prescriptions/{pr['id_prescription']}", json=body, headers=hm2).status_code == 403
    # renouvellement puis clôture
    rn = client.post(f"/api/v1/prescriptions/{pr['id_prescription']}/renew", json={}, headers=hm)
    assert rn.status_code == 201 and rn.json()["id_prescription_precedente"] == pr["id_prescription"]
    cl = client.post(f"/api/v1/prescriptions/{rn.json()['id_prescription']}/close", headers=hm)
    assert cl.json()["statut"] == "CLOTUREE"
    with engine.connect() as c:
        fut = c.execute(text("""SELECT count(*) FROM prise_traitement pt JOIN ligne_prescription USING (id_ligne)
                                WHERE id_prescription=:p AND prevue_le > now()"""), {"p": rn.json()["id_prescription"]}).scalar()
    assert fut == 0  # PRE-05


def test_dose_insuline_atypique(client):
    pid, h = new_patient(client)
    med, hm = new_pro(client)
    link(client, h, med, hm, portees=("TRAITEMENTS", "INSULINE"))
    pr = _presc(client, pid, hm, h, lignes=[{"id_medicament": _med(client, h, True), "posologie": "10 UI le soir", "dose_unites": 10,
                                             "frequence_par_jour": 1, "horaires": ["21:00"]}]).json()
    lid = pr["lignes"][0]["id_ligne"]
    ok = client.post(f"/api/v1/patients/{pid}/insuline", json={"type_insuline": "LENTE", "unites": 12, "injectee_le": NOW(), "id_ligne": lid}, headers=h)
    assert ok.json()["alertes"] == []
    bad = client.post(f"/api/v1/patients/{pid}/insuline", json={"type_insuline": "LENTE", "unites": 18, "injectee_le": NOW(), "id_ligne": lid}, headers=h)
    assert bad.json()["alertes"][0]["gravite"] == "INFO"


# ---------------------------------------------------------------- rendez-vous
def test_rendez_vous_cycle_et_chevauchement(client):
    pid, h = new_patient(client)
    pid2, h2 = new_patient(client)
    pro, hp = new_pro(client)
    link(client, h, pro, hp, portees=())
    link(client, h2, pro, hp, portees=())
    d = (datetime.now(UTC) + timedelta(days=3)).replace(minute=0, second=0, microsecond=0)
    r1 = client.post("/api/v1/rendez-vous", json={"id_professionnel": pro, "debut": d.isoformat(), "fin": (d + timedelta(minutes=30)).isoformat(), "motif": "Contrôle"}, headers=h).json()
    assert r1["statut"] == "PROPOSE"
    assert client.patch(f"/api/v1/rendez-vous/{r1['id_rdv']}", json={"action": "CONFIRMER"}, headers=h).status_code == 403
    assert client.patch(f"/api/v1/rendez-vous/{r1['id_rdv']}", json={"action": "CONFIRMER"}, headers=hp).json()["statut"] == "CONFIRME"
    # un autre patient sur un créneau chevauchant : refusé (RG-13)
    r2 = client.post("/api/v1/rendez-vous", json={"id_professionnel": pro, "debut": (d + timedelta(minutes=15)).isoformat(),
                                                   "fin": (d + timedelta(minutes=45)).isoformat()}, headers=h2)
    assert r2.status_code == 409
    # modification -> retour à PROPOSE
    m = client.patch(f"/api/v1/rendez-vous/{r1['id_rdv']}", json={"action": "MODIFIER", "debut": (d + timedelta(hours=2)).isoformat(),
                                                                   "fin": (d + timedelta(hours=2, minutes=30)).isoformat()}, headers=hp).json()
    assert m["statut"] == "PROPOSE" and m["propose_par"] == "PROFESSIONNEL"
    assert client.patch(f"/api/v1/rendez-vous/{r1['id_rdv']}", json={"action": "ANNULER"}, headers=h).json()["statut"] == "ANNULE"


def test_rappels_rdv(client):
    pid, h = new_patient(client)
    pro, hp = new_pro(client)
    link(client, h, pro, hp, portees=())
    d = datetime.now(UTC) + timedelta(hours=20)
    r = client.post("/api/v1/rendez-vous", json={"id_professionnel": pro, "debut": d.isoformat(), "fin": (d + timedelta(minutes=30)).isoformat()}, headers=h).json()
    client.patch(f"/api/v1/rendez-vous/{r['id_rdv']}", json={"action": "CONFIRMER"}, headers=hp)
    with engine.begin() as c:
        assert taches.rappels_rdv(c)["rappels"] >= 1
    with engine.begin() as c:
        taches.rappels_rdv(c)  # idempotent
        n = c.execute(text("SELECT count(*) FROM notification WHERE id_utilisateur=:p AND type='RAPPEL_RDV' AND canal='IN_APP'"), {"p": pid}).scalar()
    assert n == 1


# ---------------------------------------------------------------- IA
def _seed_history(pid, jours=20, base=1.2, spread=0.15):
    with engine.begin() as c:
        for d in range(jours):
            for k in range(2):
                v = max(0.3, min(5.5, random.gauss(base, spread)))
                c.execute(text("INSERT INTO mesure_glycemie (id_patient, valeur_g_l, contexte, mesure_le) VALUES (:p, :v, 'A_JEUN', now() - make_interval(days => :d, hours => :h))"),
                          {"p": pid, "v": round(v, 2), "d": d, "h": k * 6})


def test_ia_consentement_et_donnees(client):
    with engine.begin() as c:
        assurer_modele(c)
    pid, h = new_patient(client)
    assert client.post(f"/api/v1/patients/{pid}/predictions", headers=h).status_code == 403  # RG-16 consentement
    client.put("/api/v1/patients/me/consentement-ia", json={"accorde": True}, headers=h)
    gly(client, pid, h, 1.2)
    r = client.post(f"/api/v1/patients/{pid}/predictions", headers=h)
    assert r.status_code == 422 and "14 jours" in r.json()["error"]["message"]


def test_ia_prediction_explicable_et_alerte(client):
    with engine.begin() as c:
        assurer_modele(c)
    pid, h = new_patient(client)
    client.put("/api/v1/patients/me/consentement-ia", json={"accorde": True}, headers=h)
    _seed_history(pid, base=2.6, spread=0.5)  # glycémie très déséquilibrée
    r = client.post(f"/api/v1/patients/{pid}/predictions", headers=h)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["niveau"] == "ELEVE" and 0 <= float(p["score"]) <= 1
    assert "ne remplace pas un avis médical" in p["avertissement"]  # RG-17
    assert p["facteurs"] and p["facteurs"][0]["explication"]
    al = client.get("/api/v1/alertes", headers=h).json()["items"]
    assert any(a["indicateur"] == "prediction" for a in al)  # IAM-05
    # le pro ne voit le score qu'avec le consentement IA
    pro, hp = new_pro(client)
    link(client, h, pro, hp, portees=("GLYCEMIE",))
    assert client.get(f"/api/v1/patients/{pid}/predictions", headers=hp).status_code == 403
    client.put("/api/v1/consentements", json={"id_professionnel": pro, "portees": ["GLYCEMIE", "IA"]}, headers=h)
    assert len(client.get(f"/api/v1/patients/{pid}/predictions", headers=hp).json()["items"]) == 1
    lst = client.get("/api/v1/pro/patients", headers=hp).json()
    assert lst[0]["risque"]["niveau"] == "ELEVE"


def test_ia_patient_equilibre_faible(client):
    with engine.begin() as c:
        assurer_modele(c)
    pid, h = new_patient(client)
    client.put("/api/v1/patients/me/consentement-ia", json={"accorde": True}, headers=h)
    _seed_history(pid, base=1.1, spread=0.1)
    for i in range(4):
        client.post(f"/api/v1/patients/{pid}/activites", json={"type_activite": "Marche", "duree_min": 45, "intensite": "MODEREE",
                                                               "realisee_le": (datetime.now(UTC) - timedelta(days=i * 2)).isoformat()}, headers=h)
    p = client.post(f"/api/v1/patients/{pid}/predictions", headers=h).json()
    assert p["niveau"] == "FAIBLE"
