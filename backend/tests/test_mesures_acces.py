from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from tests.helpers import link, new_patient, new_pro


def NOW() -> str:  # noqa: N802
    return datetime.now(UTC).isoformat()


def gly(client, pid, h, v, ctx="A_JEUN", **kw):
    return client.post(f"/api/v1/patients/{pid}/glycemies",
                       json={"valeur": v, "contexte": ctx, "mesure_le": kw.pop("le", NOW()), **kw}, headers=h)


def test_glycemie_bornes_et_futur(client):
    pid, h = new_patient(client)
    assert gly(client, pid, h, 0.1).status_code == 422
    assert gly(client, pid, h, 7).status_code == 422
    futur = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    r = gly(client, pid, h, 1.0, le=futur)
    assert r.status_code == 422 and "futur" in r.json()["error"]["message"]
    assert gly(client, pid, h, 1.05).status_code == 201


def test_conversion_mmol(client):
    pid, h = new_patient(client)
    r = gly(client, pid, h, 5.5, unite="mmol/L")
    assert r.status_code == 201 and float(r.json()["valeur_g_l"]) == 0.99


def test_tension_rg07(client):
    pid, h = new_patient(client)
    r = client.post(f"/api/v1/patients/{pid}/tensions", json={"systolique": 80, "diastolique": 90, "mesure_le": NOW()}, headers=h)
    assert r.status_code == 422


def test_modification_tracee_et_suppression_logique(client):
    pid, h = new_patient(client)
    mid = gly(client, pid, h, 1.2).json()["id_mesure"]
    r = client.put(f"/api/v1/glycemies/{mid}", json={"valeur": 1.3, "contexte": "APRES_REPAS", "mesure_le": NOW()}, headers=h)
    assert r.status_code == 200 and float(r.json()["valeur_g_l"]) == 1.3
    assert client.delete(f"/api/v1/glycemies/{mid}", headers=h).status_code == 204
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=h).json()["total"] == 0


def test_autre_patient_interdit(client):
    pid, h = new_patient(client)
    _, h2 = new_patient(client)
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=h2).status_code == 403
    mid = gly(client, pid, h, 1.2).json()["id_mesure"]
    assert client.delete(f"/api/v1/glycemies/{mid}", headers=h2).status_code == 403


def test_rg03_suivi_et_consentement(client):
    pid, h = new_patient(client)
    gly(client, pid, h, 1.1)
    pro, hp = new_pro(client)
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=hp).status_code == 403
    link(client, h, pro, hp, portees=())
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=hp).status_code == 403
    client.put("/api/v1/consentements", json={"id_professionnel": pro, "portees": ["GLYCEMIE"]}, headers=h)
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=hp).status_code == 200
    assert client.get(f"/api/v1/patients/{pid}/tensions", headers=hp).status_code == 403
    assert client.get(f"/api/v1/patients/{pid}/hba1c", headers=hp).status_code == 403  # RG-23
    client.put("/api/v1/consentements", json={"id_professionnel": pro, "portees": []}, headers=h)
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=hp).status_code == 403  # CON-02 immédiat
    c = client.get("/api/v1/consentements", headers=h).json()
    assert len(c["en_cours"]) == 0 and len(c["historique"]) == 1
    actions = {a["action"] for a in client.get("/api/v1/me/acces", headers=h).json()}
    assert {"LECTURE_DOSSIER", "ACCES_REFUSE"} <= actions  # TRA-03


def test_fin_suivi_coupe_acces(client):
    pid, h = new_patient(client)
    pro, hp = new_pro(client)
    sid = link(client, h, pro, hp, portees=("GLYCEMIE", "TENSION"))
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=hp).status_code == 200
    assert client.patch(f"/api/v1/suivis/{sid}", json={"action": "TERMINER"}, headers=h).status_code == 200
    assert client.get(f"/api/v1/patients/{pid}/glycemies", headers=hp).status_code == 403


def test_suivi_doublon_et_acceptation_par_initiateur(client):
    _, h = new_patient(client)
    pro, _ = new_pro(client)
    r = client.post("/api/v1/suivis", json={"id_professionnel": pro}, headers=h)
    assert client.post("/api/v1/suivis", json={"id_professionnel": pro}, headers=h).status_code == 409
    assert client.patch(f"/api/v1/suivis/{r.json()['id_suivi']}", json={"action": "ACCEPTER"}, headers=h).status_code == 403


def test_consentement_sans_suivi_refuse(client):
    _, h = new_patient(client)
    pro, _ = new_pro(client)
    r = client.put("/api/v1/consentements", json={"id_professionnel": pro, "portees": ["GLYCEMIE"]}, headers=h)
    assert r.status_code == 403


def test_pro_peut_saisir_hba1c_pas_glycemie(client):
    pid, h = new_patient(client)
    pro, hp = new_pro(client)
    link(client, h, pro, hp, portees=("GLYCEMIE", "HBA1C"))
    assert gly(client, pid, hp, 1.0).status_code == 403
    r = client.post(f"/api/v1/patients/{pid}/hba1c", json={"valeur_pct": 7.4, "prelevee_le": datetime.now(UTC).date().isoformat()}, headers=hp)
    assert r.status_code == 201 and r.json()["source"] == "PROFESSIONNEL"


def test_idempotence_id_client(client):
    pid, h = new_patient(client)
    cid = str(uuid.uuid4())
    a = gly(client, pid, h, 1.1, id_client=cid).json()
    b = gly(client, pid, h, 1.1, id_client=cid).json()
    assert a["id_mesure"] == b["id_mesure"] and b["doublon"] is True


def test_stats_glycemie(client):
    pid, h = new_patient(client)
    for i, v in enumerate([0.9, 1.2, 1.5, 2.0, 0.65]):
        gly(client, pid, h, v, le=(datetime.now(UTC) - timedelta(days=i)).isoformat())
    s = client.get(f"/api/v1/patients/{pid}/glycemies/stats?jours=30", headers=h).json()
    assert s["nb_mesures"] == 5 and s["tir"] == 60.0 and s["nb_hypo"] == 1 and s["nb_hyper"] == 1
    assert len(s["serie"]) == 5


def test_imc_et_variation_poids(client):
    pid, h = new_patient(client)
    client.post(f"/api/v1/patients/{pid}/poids", json={"poids_kg": 80, "mesure_le": (datetime.now(UTC) - timedelta(days=20)).isoformat()}, headers=h)
    r = client.post(f"/api/v1/patients/{pid}/poids", json={"poids_kg": 75, "mesure_le": NOW()}, headers=h)
    assert any("Variation" in a["message"] for a in r.json()["alertes"])  # -6,25 % > 5 %
    s = client.get(f"/api/v1/patients/{pid}/poids/stats", headers=h).json()
    assert s["imc"] == 27.5 and s["variation_30j_pct"] == -6.2
