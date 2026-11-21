from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import hash_password
from app.db.session import engine

PWD = "MotDePasse123"


def register(client: TestClient, role="PATIENT", **extra) -> tuple[str, dict]:
    email = f"{role.lower()}-{uuid.uuid4().hex[:10]}@test.sn"
    body = {"email": email, "mot_de_passe": PWD, "role": role, **extra}
    r = client.post("/api/v1/auth/register", json=body)
    assert r.status_code == 201, r.text
    return email, r.json()


def activate(client: TestClient, email: str, otp: str) -> dict:
    r = client.post("/api/v1/auth/verify-otp", json={"identifiant": email, "code": otp})
    assert r.status_code == 200, r.text
    return r.json()


def auth(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


PROFIL = {"nom": "Diop", "prenom": "Awa", "date_naissance": "1975-04-12", "sexe": "F", "type_diabete": "TYPE_2", "taille_cm": 165}


def new_patient(client: TestClient, profil: dict | None = None) -> tuple[str, dict]:
    email, r = register(client)
    h = auth(activate(client, email, r["dev_otp"]))
    rr = client.put("/api/v1/patients/me", json=profil or PROFIL, headers=h)
    assert rr.status_code == 200, rr.text
    return r["id"], h


def new_pro(client: TestClient, categorie="MEDECIN", valider=True) -> tuple[str, dict]:
    email, r = register(client, "PROFESSIONNEL", professionnel={
        "nom": "Ndiaye", "prenom": "Fatou", "categorie": categorie, "specialite": "Diabétologie",
        "numero_ordre": uuid.uuid4().hex[:10], "structure": "Hôpital Abass Ndao"})
    tokens = activate(client, email, r["dev_otp"])
    if valider:
        with engine.begin() as c:
            c.execute(text("UPDATE professionnel_sante SET valide=true, valide_le=now() WHERE id_professionnel=:i"), {"i": r["id"]})
    return r["id"], auth(tokens)


def new_admin() -> tuple[str, str]:
    email = f"admin-{uuid.uuid4().hex[:8]}@test.sn"
    with engine.begin() as c:
        uid = c.execute(text("INSERT INTO utilisateur (email, mot_de_passe_hash, role, statut) VALUES (:e,:h,'ADMIN','ACTIF') RETURNING id_utilisateur"),
                        {"e": email, "h": hash_password(PWD)}).scalar()
    return str(uid), email


def admin_login(client: TestClient, email: str) -> dict:
    """Connexion administrateur en deux étapes (mot de passe puis code à usage unique)."""
    r = client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).json()
    assert r.get("mfa_requis") is True, r
    t = client.post("/api/v1/auth/login/mfa", json={"identifiant": email, "code": r["dev_otp"]})
    assert t.status_code == 200, t.text
    return t.json()


def admin_headers(client: TestClient) -> dict:
    _, email = new_admin()
    return auth(admin_login(client, email))


def link(client: TestClient, patient_h: dict, pro_id: str, pro_h: dict, portees=("GLYCEMIE",)) -> str:
    r = client.post("/api/v1/suivis", json={"id_professionnel": pro_id}, headers=patient_h)
    assert r.status_code == 201, r.text
    sid = r.json()["id_suivi"]
    r = client.patch(f"/api/v1/suivis/{sid}", json={"action": "ACCEPTER"}, headers=pro_h)
    assert r.status_code == 200, r.text
    if portees:
        r = client.put("/api/v1/consentements", json={"id_professionnel": pro_id, "portees": list(portees)}, headers=patient_h)
        assert r.status_code == 200, r.text
    return sid
