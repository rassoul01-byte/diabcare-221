from __future__ import annotations

import random
import uuid
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import text

from app.db.session import engine
from app.jobs import taches
from app.services.notifications import OUTBOX, TZ
from tests.helpers import PWD, admin_headers, auth, link, new_patient, new_pro
from tests.test_mesures_acces import gly


# ---------------------------------------------------------------- ACC-01
def test_sync_idempotente_et_erreurs_isolees(client):
    pid, h = new_patient(client)
    c1, c2, c3 = (str(uuid.uuid4()) for _ in range(3))
    ancien = (datetime.now(UTC) - timedelta(hours=5)).replace(microsecond=0)
    body = {"mesures": [
        {"type": "glycemies", "id_client": c1, "data": {"valeur": 1.1, "contexte": "A_JEUN", "mesure_le": ancien.isoformat()}},
        {"type": "glycemies", "id_client": c2, "data": {"valeur": 9.9, "mesure_le": ancien.isoformat()}},   # 9,9 g/L : hors bornes
        {"type": "tensions", "id_client": c3, "data": {"systolique": 125, "diastolique": 80, "mesure_le": ancien.isoformat()}},
    ]}
    r = client.post("/api/v1/sync/mesures", json=body, headers=h).json()["resultats"]
    assert [x["statut"] for x in r] == ["CREE", "ERREUR", "CREE"]
    r2 = client.post("/api/v1/sync/mesures", json=body, headers=h).json()["resultats"]
    assert [x["statut"] for x in r2] == ["DOUBLON", "ERREUR", "DOUBLON"]   # jamais d'écrasement
    m = client.get(f"/api/v1/patients/{pid}/glycemies", headers=h).json()["items"][0]
    assert m["source"] == "SYNC_HORS_LIGNE" and datetime.fromisoformat(m["mesure_le"]) == ancien  # RG-22 horodatage d'origine


# ---------------------------------------------------------------- ACC-02
def _patient_tel(client):
    pid, h = new_patient(client)
    tel = f"+22177{random.randint(1000000, 9999999)}"
    with engine.begin() as c:
        c.execute(text("UPDATE utilisateur SET telephone=:t, telephone_verifie=true WHERE id_utilisateur=:i"), {"t": tel, "i": pid})
    return pid, h, tel


def test_sms_secret_obligatoire(client):
    r = client.post("/api/v1/sms/inbound", json={"from": "+221770000000", "text": "GLY 1,05"})
    assert r.status_code == 401


def test_sms_glycemie_et_alerte(client):
    pid, h, tel = _patient_tel(client)
    hdr = {"X-SMS-Secret": "dev-sms-secret"}
    r = client.post("/api/v1/sms/inbound", json={"from": tel, "text": "GLY 1,05 JEUN"}, headers=hdr).json()
    assert "1,05 g/L enregistrée" in r["reponse"]
    assert OUTBOX[-1]["to"] == tel  # accusé de réception
    r = client.post("/api/v1/sms/inbound", json={"from": tel, "text": "gly 0,45"}, headers=hdr).json()
    assert "ATTENTION" in r["reponse"]
    items = client.get(f"/api/v1/patients/{pid}/glycemies", headers=h).json()["items"]
    assert {i["source"] for i in items} == {"SMS"}
    r = client.post("/api/v1/sms/inbound", json={"from": tel, "text": "TA 150/95"}, headers=hdr).json()
    assert "150/95" in r["reponse"]
    r = client.post("/api/v1/sms/inbound", json={"from": tel, "text": "bonjour"}, headers=hdr).json()
    assert "Format" in r["reponse"]
    r = client.post("/api/v1/sms/inbound", json={"from": "+221700000001", "text": "GLY 1"}, headers=hdr).json()
    assert "non reconnu" in r["reponse"]


# ---------------------------------------------------------------- PAT-05
def test_export_pdf_csv_et_audit(client):
    pid, h = new_patient(client)
    gly(client, pid, h, 1.3)
    r = client.get("/api/v1/patients/me/export?format=pdf", headers=h)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    r = client.get("/api/v1/patients/me/export?format=csv", headers=h)
    assert "glycemie" in r.text
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM journal_audit WHERE id_utilisateur=:i AND action='EXPORT_DOSSIER'"), {"i": pid}).scalar() == 2


def test_synthese_et_historique(client):
    pid, h = new_patient(client)
    gly(client, pid, h, 1.3)
    client.post(f"/api/v1/patients/{pid}/poids", json={"poids_kg": 70, "mesure_le": datetime.now(UTC).isoformat()}, headers=h)
    s = client.get(f"/api/v1/patients/{pid}/synthese", headers=h).json()
    assert float(s["derniere_glycemie"]["valeur_g_l"]) == 1.3 and float(s["dernier_poids"]["poids_kg"]) == 70
    hist = client.get(f"/api/v1/patients/{pid}/historique?types=poids", headers=h).json()
    assert [i["type"] for i in hist["items"]] == ["poids"]
    # pro avec GLYCEMIE seulement : la synthèse masque le poids
    pro, hp = new_pro(client)
    link(client, h, pro, hp, portees=("GLYCEMIE",))
    s = client.get(f"/api/v1/patients/{pid}/synthese", headers=hp).json()
    assert "dernier_poids" not in s and "derniere_glycemie" in s


# ---------------------------------------------------------------- ADM
def test_admin_validation_pro_et_suspension(client):
    ha = admin_headers(client)
    pro, hp = new_pro(client, valider=False)
    assert client.get("/api/v1/pro/dashboard", headers=hp).status_code == 403  # RG-02
    lst = client.get("/api/v1/admin/utilisateurs?a_valider=true", headers=ha).json()["items"]
    assert any(u["id_utilisateur"] == pro for u in lst)
    assert client.patch(f"/api/v1/admin/utilisateurs/{pro}", json={"action": "VALIDER_PRO"}, headers=ha).status_code == 200
    assert client.get("/api/v1/pro/dashboard", headers=hp).status_code == 200
    # suspension : effet immédiat sur le jeton d'accès + sessions révoquées
    client.patch(f"/api/v1/admin/utilisateurs/{pro}", json={"action": "SUSPENDRE"}, headers=ha)
    assert client.get("/api/v1/pro/dashboard", headers=hp).status_code == 401
    # un patient n'accède pas à l'administration
    _, h = new_patient(client)
    assert client.get("/api/v1/admin/utilisateurs", headers=h).status_code == 403


def test_admin_suppression_anonymise(client):
    ha = admin_headers(client)
    pid, h = new_patient(client)
    gly(client, pid, h, 1.0)
    assert client.patch(f"/api/v1/admin/utilisateurs/{pid}", json={"action": "SUPPRIMER"}, headers=ha).status_code == 200
    with engine.connect() as c:
        u = c.execute(text("SELECT email, statut FROM utilisateur WHERE id_utilisateur=:i"), {"i": pid}).first()
        assert u.email is None and u.statut == "SUPPRIME"
        assert c.execute(text("SELECT count(*) FROM journal_audit WHERE id_utilisateur=:i"), {"i": pid}).scalar() > 0  # audit conservé


def test_admin_regle_versionnee_et_revalidation(client):
    ha = admin_headers(client)
    regles = client.get("/api/v1/admin/regles-alerte", headers=ha).json()
    r = next(x for x in regles if x["code"] == "HBA1C_ELEVEE")
    body = {k: r[k] for k in ("code", "libelle", "indicateur", "operateur", "mode_evaluation", "utilise_cible_patient", "nb_consecutif",
                              "fenetre_jours", "gravite", "message_modele", "active")}
    body.update(seuil=8.5, seuil_secondaire=None, seuil_min=None, seuil_max=None, validee_medicalement=False)
    u = client.put(f"/api/v1/admin/regles-alerte/{r['id_regle']}", json=body, headers=ha).json()
    assert u["version"] == r["version"] + 1 and float(u["seuil"]) == 8.5
    assert len(client.get(f"/api/v1/admin/regles-alerte/{r['id_regle']}/versions", headers=ha).json()) >= 2
    body["seuil"] = 8.0
    client.put(f"/api/v1/admin/regles-alerte/{r['id_regle']}", json=body, headers=ha)


def test_admin_supervision_audit_modeles(client):
    ha = admin_headers(client)
    s = client.get("/api/v1/admin/supervision", headers=ha).json()
    assert "indicateurs" in s and s["indicateurs"]["cible_pct_3_mesures"] == 60
    a = client.get("/api/v1/admin/audit?action=CONNEXION", headers=ha).json()
    assert a["total"] > 0
    m = client.get("/api/v1/admin/modeles", headers=ha).json()
    assert m["actif"]["metriques"]["auc_roc"] > 0.8


# ---------------------------------------------------------------- tâches système
def test_escalade_critique(client):
    pid, h = new_patient(client)
    pro, hp = new_pro(client)
    link(client, h, pro, hp, portees=("GLYCEMIE",))
    gly(client, pid, h, 0.45)
    with engine.begin() as c:
        c.execute(text("UPDATE alerte SET declenchee_le = now() - interval '20 minutes' WHERE id_patient=:p"), {"p": pid})
    with engine.begin() as c:
        assert taches.escalader_alertes(c)["escaladees"] == 1
    with engine.connect() as c:
        canaux = {r[0] for r in c.execute(text("SELECT canal FROM notification WHERE id_utilisateur=:u AND type='ALERTE_ESCALADE'"), {"u": pro})}
    assert "IN_APP" in canaux and "EMAIL" in canaux
    with engine.begin() as c:
        assert taches.escalader_alertes(c)["escaladees"] == 0  # une seule escalade


def test_rappel_mesure(client):
    pid, h = new_patient(client)
    client.put("/api/v1/me/preferences", json={"creneaux_mesure": ["07:30"], "rappels_mesure": True}, headers=h)
    t = datetime.now(TZ).replace(hour=8, minute=0, second=0, microsecond=0)
    with engine.begin() as c:
        taches.rappels_mesure(c, t)
        taches.rappels_mesure(c, t + timedelta(minutes=10))
        n = c.execute(text("SELECT count(*) FROM notification WHERE id_utilisateur=:p AND type='RAPPEL_MESURE' AND canal='IN_APP'"), {"p": pid}).scalar()
    assert n == 1


def test_tache_quotidienne(client):
    with engine.begin() as c:
        out = taches.quotidien(c)
    assert "prises_generees" in out


def test_preferences_plage_silencieuse_incomplete(client):
    _, h = new_patient(client)
    r = client.put("/api/v1/me/preferences", json={"silence_debut": "22:00"}, headers=h)
    assert r.status_code == 422


def test_objectifs_verrouilles_par_medecin(client):
    pid, h = new_patient(client)
    med, hm = new_pro(client)
    link(client, h, med, hm, portees=())
    r = client.put(f"/api/v1/patients/{pid}/objectifs", json={"glycemie_cible_min": 0.8, "glycemie_cible_max": 1.6, "hba1c_objectif": 7.5, "verrouiller": True}, headers=hm)
    assert r.status_code == 200 and float(r.json()["hba1c_objectif"]) == 7.5
    r = client.put(f"/api/v1/patients/{pid}/objectifs", json={"glycemie_cible_min": 0.7, "glycemie_cible_max": 1.8}, headers=h)
    assert r.status_code == 403


_ = (PWD, auth, time)
