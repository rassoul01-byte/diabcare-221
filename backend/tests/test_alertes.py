from __future__ import annotations

import random
from datetime import UTC, datetime, time

from sqlalchemy import text

from app.db.session import engine
from app.services.notifications import fin_silence
from tests.helpers import link, new_patient, new_pro
from tests.test_mesures_acces import NOW, gly


def _alertes(client, h, **q):
    return client.get("/api/v1/alertes", params=q, headers=h).json()["items"]


def test_hypo_severe_une_seule_alerte_critique(client):
    """[R5] 0,50 g/L : uniquement l'alerte la plus grave."""
    pid, h = new_patient(client)
    r = gly(client, pid, h, 0.50).json()
    assert [a["gravite"] for a in r["alertes"]] == ["CRITIQUE"]


def test_hyper_moderee_et_severe(client):
    pid, h = new_patient(client)
    assert [a["gravite"] for a in gly(client, pid, h, 2.0).json()["alertes"]] == ["MODEREE"]
    assert [a["gravite"] for a in gly(client, pid, h, 2.8).json()["alertes"]] == ["CRITIQUE"]


def test_anti_doublon_une_heure(client):
    pid, h = new_patient(client)
    gly(client, pid, h, 2.0)
    assert gly(client, pid, h, 2.1).json()["alertes"] == []
    al = _alertes(client, h)
    assert len(al) == 1 and al[0]["occurrences"] == 2


def test_cible_personnalisee(client):
    """[R26] la règle non sévère suit les cibles du patient."""
    pid, h = new_patient(client)
    client.put(f"/api/v1/patients/{pid}/objectifs", json={"glycemie_cible_min": 0.8, "glycemie_cible_max": 1.4}, headers=h)
    assert [a["gravite"] for a in gly(client, pid, h, 1.6).json()["alertes"]] == ["MODEREE"]


def test_resolution_automatique(client):
    pid, h = new_patient(client)
    gly(client, pid, h, 2.0)
    gly(client, pid, h, 1.1)
    assert _alertes(client, h)[0]["statut"] == "RESOLUE"


def test_tension_trois_mesures_ou_diastolique(client):
    pid, h = new_patient(client)
    for _ in range(2):
        r = client.post(f"/api/v1/patients/{pid}/tensions", json={"systolique": 130, "diastolique": 95, "mesure_le": NOW()}, headers=h)
        assert r.json()["alertes"] == []
    r = client.post(f"/api/v1/patients/{pid}/tensions", json={"systolique": 132, "diastolique": 92, "mesure_le": NOW()}, headers=h)
    assert [a["gravite"] for a in r.json()["alertes"]] == ["MODEREE"]   # [R6] diastolique seule
    r = client.post(f"/api/v1/patients/{pid}/tensions", json={"systolique": 185, "diastolique": 100, "mesure_le": NOW()}, headers=h)
    assert [a["gravite"] for a in r.json()["alertes"]] == ["ELEVEE"]


def test_hba1c_elevee(client):
    pid, h = new_patient(client)
    r = client.post(f"/api/v1/patients/{pid}/hba1c", json={"valeur_pct": 8.6, "prelevee_le": datetime.now(UTC).date().isoformat()}, headers=h)
    assert r.json()["alertes"][0]["message"].startswith("HbA1c élevée : 8,6 %")


def test_pro_notifie_et_filtre_par_consentement(client):
    pid, h = new_patient(client)
    pro, hp = new_pro(client)
    link(client, h, pro, hp, portees=("TENSION",))
    gly(client, pid, h, 0.45)
    assert _alertes(client, hp) == []  # pas de consentement GLYCEMIE
    client.put("/api/v1/consentements", json={"id_professionnel": pro, "portees": ["TENSION", "GLYCEMIE"]}, headers=h)
    assert len(_alertes(client, hp)) == 1
    aid = _alertes(client, h)[0]["id_alerte"]
    assert client.patch(f"/api/v1/alertes/{aid}", json={"action": "RESOUDRE"}, headers=h).status_code == 403
    assert client.patch(f"/api/v1/alertes/{aid}", json={"action": "ACQUITTER"}, headers=h).json()["statut"] == "ACQUITTEE"
    assert client.patch(f"/api/v1/alertes/{aid}", json={"action": "RESOUDRE"}, headers=hp).json()["statut"] == "RESOLUE"


def test_notifications_canaux(client):
    pid, h = new_patient(client)
    with engine.begin() as c:
        c.execute(text("UPDATE utilisateur SET telephone=:t WHERE id_utilisateur=:i"), {"t": f"+22177{random.randint(1000000, 9999999)}", "i": pid})
    gly(client, pid, h, 0.45)
    with engine.connect() as c:
        canaux = {r[0] for r in c.execute(text("SELECT canal FROM notification WHERE id_utilisateur=:i AND type='ALERTE'"), {"i": pid})}
    assert canaux == {"IN_APP", "SMS", "EMAIL"}  # NOT-04
    assert client.get("/api/v1/notifications", headers=h).json()["non_lues"] >= 1
    client.post("/api/v1/notifications/tout-lire", headers=h)
    assert client.get("/api/v1/notifications", headers=h).json()["non_lues"] == 0


def test_heures_silencieuses():
    prefs = {"silence_debut": time(22, 0), "silence_fin": time(7, 0)}
    t = datetime(2026, 11, 20, 23, 30, tzinfo=UTC)
    assert fin_silence(t, prefs) == datetime(2026, 11, 21, 7, 0, tzinfo=UTC)
    t2 = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
    assert fin_silence(t2, prefs) == t2
