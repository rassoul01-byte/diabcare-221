from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import engine
from tests.helpers import PROFIL, PWD, activate, auth, new_pro, register


@pytest.fixture(scope="module")
def client(db_url):
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_inscription_mot_de_passe_trop_court(client):
    r = client.post("/api/v1/auth/register", json={"email": "x@test.sn", "mot_de_passe": "court1", "role": "PATIENT"})
    assert r.status_code == 422
    assert "10 caractères" in r.json()["error"]["message"]


def test_inscription_doublon(client):
    email, _ = register(client)
    r = client.post("/api/v1/auth/register", json={"email": email, "mot_de_passe": PWD, "role": "PATIENT"})
    assert r.status_code == 409


def test_inscription_admin_interdite(client):
    r = client.post("/api/v1/auth/register", json={"email": "a@test.sn", "mot_de_passe": PWD, "role": "ADMIN"})
    assert r.status_code == 422


def test_telephone_senegalais_normalise(client):
    r = client.post("/api/v1/auth/register", json={"telephone": "77 123 45 67", "mot_de_passe": PWD, "role": "PATIENT"})
    assert r.status_code == 201
    with engine.connect() as c:
        assert c.execute(text("SELECT telephone FROM utilisateur WHERE id_utilisateur=:i"), {"i": r.json()["id"]}).scalar() == "+221771234567"


def test_parcours_complet_otp_connexion(client):
    email, r = register(client)
    # connexion refusée tant que le compte n'est pas activé
    assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).status_code == 403
    tokens = activate(client, email, r["dev_otp"])
    me = client.get("/api/v1/auth/me", headers=auth(tokens)).json()
    assert me["role"] == "PATIENT" and me["profil_complet"] is False
    assert client.put("/api/v1/patients/me", json=PROFIL, headers=auth(tokens)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth(tokens)).json()["profil_complet"] is True


def test_otp_trois_essais_max(client):
    email, r = register(client)
    bad = "000000" if r["dev_otp"] != "000000" else "111111"
    for i in range(3):
        rr = client.post("/api/v1/auth/verify-otp", json={"identifiant": email, "code": bad})
        assert rr.status_code == 400
    # même le bon code est refusé après 3 échecs
    rr = client.post("/api/v1/auth/verify-otp", json={"identifiant": email, "code": r["dev_otp"]})
    assert rr.json()["error"]["code"] == "OTP_LOCKED"
    # un nouveau code fonctionne
    new = client.post("/api/v1/auth/resend-otp", json={"identifiant": email}).json()["dev_otp"]
    activate(client, email, new)


def test_otp_expire(client):
    email, r = register(client)
    with engine.begin() as c:
        c.execute(text("UPDATE code_otp SET expire_le = now() - interval '1 minute' WHERE id_utilisateur=:i"), {"i": r["id"]})
    rr = client.post("/api/v1/auth/verify-otp", json={"identifiant": email, "code": r["dev_otp"]})
    assert rr.json()["error"]["code"] == "OTP_EXPIRED"


def test_verrouillage_apres_5_echecs(client):
    email, r = register(client)
    activate(client, email, r["dev_otp"])
    for _ in range(4):
        assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": "mauvais123456"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": "mauvais123456"}).status_code == 423
    # même avec le bon mot de passe pendant 15 min
    assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).status_code == 423


def test_refresh_rotation_et_detection_reutilisation(client):
    email, r = register(client)
    t1 = activate(client, email, r["dev_otp"])
    t2 = client.post("/api/v1/auth/refresh", json={"refresh_token": t1["refresh_token"]}).json()
    assert "access_token" in t2
    # réutilisation de l'ancien jeton → refus et révocation de toutes les sessions
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": t1["refresh_token"]}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": t2["refresh_token"]}).status_code == 401


def test_logout_revoque_le_refresh(client):
    email, r = register(client)
    t = activate(client, email, r["dev_otp"])
    assert client.post("/api/v1/auth/logout", json={"refresh_token": t["refresh_token"]}, headers=auth(t)).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": t["refresh_token"]}).status_code == 401


def test_mot_de_passe_oublie(client):
    email, r = register(client)
    t = activate(client, email, r["dev_otp"])
    code = client.post("/api/v1/auth/password/forgot", json={"identifiant": email}).json()["dev_otp"]
    rr = client.post("/api/v1/auth/password/reset", json={"identifiant": email, "code": code, "nouveau_mot_de_passe": "NouveauMdp2026"})
    assert rr.status_code == 200
    assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": "NouveauMdp2026"}).status_code == 200
    # les anciennes sessions sont révoquées
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": t["refresh_token"]}).status_code == 401


def test_forgot_anti_enumeration(client):
    r = client.post("/api/v1/auth/password/forgot", json={"identifiant": "inconnu@test.sn"})
    assert r.status_code == 200 and "dev_otp" not in r.json()


def test_pro_non_valide_bloque(client):
    _, h = new_pro(client, valider=False)
    r = client.get("/api/v1/professionnels", headers=h)
    assert r.status_code == 200  # annuaire accessible à tout utilisateur connecté
    assert client.get("/api/v1/auth/me", headers=h).json()["valide"] is False


def test_profil_date_naissance_future_refusee(client):
    email, r = register(client)
    h = auth(activate(client, email, r["dev_otp"]))
    rr = client.put("/api/v1/patients/me", json={**PROFIL, "date_naissance": "2999-01-01"}, headers=h)
    assert rr.status_code == 422


def test_audit_connexion(client):
    email, r = register(client)
    activate(client, email, r["dev_otp"])
    client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD})
    with engine.connect() as c:
        actions = [x[0] for x in c.execute(text("SELECT action FROM journal_audit WHERE id_utilisateur=:i ORDER BY id_audit"), {"i": r["id"]})]
    assert actions[:3] == ["INSCRIPTION", "ACTIVATION_COMPTE", "CONNEXION"]


def test_entetes_securite(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"


def test_refresh_par_cookie_httponly(client):
    email, r = register(client)
    activate(client, email, r["dev_otp"])
    client.cookies.clear()
    lr = client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD})
    sc = lr.headers["set-cookie"]
    assert "dc_refresh=" in sc and "HttpOnly" in sc and "SameSite=strict" in sc.replace("Strict", "strict")
    rr = client.post("/api/v1/auth/refresh")  # sans corps : le cookie est utilisé
    assert rr.status_code == 200 and "access_token" in rr.json()
    client.cookies.clear()
