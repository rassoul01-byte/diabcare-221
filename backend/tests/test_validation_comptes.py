"""Chaque nouveau compte doit être validé par l'administrateur avant de pouvoir être utilisé."""
from __future__ import annotations

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine
from app.services.notifications import OUTBOX
from tests.helpers import PWD, admin_login, auth, new_admin, register


@pytest.fixture()
def validation(monkeypatch):
    monkeypatch.setattr(settings, "validation_comptes", True)


def _statut(uid: str) -> str:
    with engine.begin() as c:
        return c.execute(text("SELECT statut::text FROM utilisateur WHERE id_utilisateur=:i"), {"i": uid}).scalar()


def test_patient_attend_la_validation_de_l_admin(client, validation):
    _, admin_email = new_admin()
    ha = auth(admin_login(client, admin_email))
    email, r = register(client)

    # le code vérifie le contact mais n'ouvre pas de session
    OUTBOX.clear()
    v = client.post("/api/v1/auth/verify-otp", json={"identifiant": email, "code": r["dev_otp"]})
    # l'administrateur reçoit aussi un e-mail
    assert any(m["to"] == admin_email and email in m["texte"] for m in OUTBOX)
    assert v.status_code == 200 and v.json()["statut"] == "A_VALIDER" and "access_token" not in v.json()
    assert _statut(r["id"]) == "A_VALIDER"

    # connexion refusée tant que l'admin n'a pas validé
    lg = client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD})
    assert lg.status_code == 403 and lg.json()["error"]["code"] == "PENDING_APPROVAL"

    # l'admin est prévenu et retrouve le compte dans « à valider »
    notifs = client.get("/api/v1/notifications", headers=ha).json()
    items = notifs["items"] if isinstance(notifs, dict) else notifs
    assert any(n["type"] == "COMPTE_A_VALIDER" and email in (n.get("contenu") or "") for n in items)
    lst = client.get("/api/v1/admin/utilisateurs", params={"a_valider": True, "q": email}, headers=ha).json()["items"]
    assert [u["id_utilisateur"] for u in lst] == [r["id"]]

    # validation : l'utilisateur est prévenu par e-mail et peut se connecter
    OUTBOX.clear()
    ok = client.patch(f"/api/v1/admin/utilisateurs/{r['id']}", json={"action": "ACTIVER"}, headers=ha)
    assert ok.status_code == 200, ok.text
    assert any(m["to"] == email and "validé" in m["texte"] for m in OUTBOX)
    lg = client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD})
    assert lg.status_code == 200 and lg.json()["access_token"]


def test_admin_ne_peut_pas_activer_un_compte_non_verifie(client, validation):
    _, admin_email = new_admin()
    ha = auth(admin_login(client, admin_email))
    _, r = register(client)  # code jamais saisi
    rr = client.patch(f"/api/v1/admin/utilisateurs/{r['id']}", json={"action": "ACTIVER"}, headers=ha)
    assert rr.status_code == 422
    assert _statut(r["id"]) == "EN_ATTENTE"


def test_professionnel_se_connecte_mais_reste_restreint_jusqu_a_validation(client, validation):
    import uuid
    email, r = register(client, "PROFESSIONNEL", professionnel={
        "nom": "Sow", "prenom": "Aliou", "categorie": "MEDECIN", "specialite": "Médecine générale",
        "numero_ordre": uuid.uuid4().hex[:10], "structure": "Centre de santé"})
    v = client.post("/api/v1/auth/verify-otp", json={"identifiant": email, "code": r["dev_otp"]}).json()
    # session ouverte pour déposer son justificatif, mais aucun accès patient tant qu'il n'est pas validé
    assert v["access_token"]
    me = client.get("/api/v1/auth/me", headers=auth(v)).json()
    assert me["role"] == "PROFESSIONNEL" and not me.get("valide")
