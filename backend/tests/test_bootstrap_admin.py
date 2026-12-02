"""Premier administrateur créé au démarrage (DIABCARE_BOOTSTRAP_ADMIN_EMAIL)."""
from __future__ import annotations

import uuid

from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine
from app.services.bootstrap import creer_admin_initial
from tests.helpers import PWD, admin_login, register


def test_admin_initial_cree_une_seule_fois_puis_mot_de_passe_oublie(client, monkeypatch):
    email = f"boot-{uuid.uuid4().hex[:8]}@exemple.sn"
    assert creer_admin_initial(email.upper()) is True
    assert creer_admin_initial(email) is False  # jamais recréé ni modifié
    with engine.begin() as c:
        row = c.execute(text("SELECT role::text, statut::text FROM utilisateur WHERE email=:e"), {"e": email}).one()
    assert row == ("ADMIN", "ACTIF")

    # le mot de passe aléatoire est inconnu : la connexion échoue
    lg = client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD})
    assert lg.status_code == 401

    # l'administrateur définit son mot de passe avec « Mot de passe oublié »
    monkeypatch.setattr(settings, "expose_otp", True)
    code = client.post("/api/v1/auth/password/forgot", json={"identifiant": email}).json()["dev_otp"]
    r = client.post("/api/v1/auth/password/reset", json={"identifiant": email, "code": code, "nouveau_mot_de_passe": PWD})
    assert r.status_code == 200
    assert admin_login(client, email)["access_token"]


def test_adresse_d_un_autre_role_ignoree(client):
    email, _ = register(client)
    assert creer_admin_initial(email) is False
    with engine.begin() as c:
        assert c.execute(text("SELECT role::text FROM utilisateur WHERE email=:e"), {"e": email}).scalar() == "PATIENT"
