"""Revue v2 : administration renforcée et sécurité du compte."""
from __future__ import annotations

import random

from sqlalchemy import text

from app.db.session import engine
from tests.helpers import PWD, activate, admin_headers, admin_login, auth, new_admin, new_patient, new_pro, register
from tests.test_mesures_acces import gly

PDF = b"%PDF-1.4\n%test\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


# ---------------------------------------------------------------- MFA
def test_admin_mot_de_passe_seul_insuffisant(client):
    _, email = new_admin()
    r = client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).json()
    assert r["mfa_requis"] is True and "access_token" not in r
    assert client.post("/api/v1/auth/login/mfa", json={"identifiant": email, "code": "000000" if r["dev_otp"] != "000000" else "111111"}).status_code == 400
    t = admin_login(client, email)
    assert t["role"] == "ADMIN"


def test_patient_sans_mfa(client):
    email, r = register(client)
    activate(client, email, r["dev_otp"])
    assert "access_token" in client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).json()


# ---------------------------------------------------------------- comptes
def test_creation_administrateur_par_invitation(client):
    ha = admin_headers(client)
    email = f"nouvel-admin-{random.randint(1, 10**9)}@test.sn"
    r = client.post("/api/v1/admin/administrateurs", json={"email": email}, headers=ha)
    assert r.status_code == 201
    # l'invité définit son mot de passe avec le code reçu puis se connecte avec double authentification
    rr = client.post("/api/v1/auth/password/reset", json={"identifiant": email, "code": r.json()["dev_otp"], "nouveau_mot_de_passe": PWD})
    assert rr.status_code == 200
    assert admin_login(client, email)["role"] == "ADMIN"
    assert client.post("/api/v1/admin/administrateurs", json={"email": email}, headers=ha).status_code == 409


def test_fiche_compte_deverrouillage_revocation(client):
    ha = admin_headers(client)
    email, r = register(client)
    activate(client, email, r["dev_otp"])
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": "mauvais123456"})
    f = client.get(f"/api/v1/admin/utilisateurs/{r['id']}", headers=ha).json()
    assert f["verrouille"] is True and f["echecs_connexion_30j"] >= 5 and f["sessions"]
    client.patch(f"/api/v1/admin/utilisateurs/{r['id']}", json={"action": "DEVERROUILLER"}, headers=ha)
    assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).status_code == 200
    client.patch(f"/api/v1/admin/utilisateurs/{r['id']}", json={"action": "REVOQUER_SESSIONS"}, headers=ha)
    assert client.get(f"/api/v1/admin/utilisateurs/{r['id']}", headers=ha).json()["sessions"] == []
    assert client.patch(f"/api/v1/admin/utilisateurs/{r['id']}", json={"action": "REINITIALISER_MDP"}, headers=ha).status_code == 200


def test_admin_ne_peut_pas_se_suspendre(client):
    """Un administrateur ne peut agir sur son propre compte : il reste toujours au moins un administrateur actif."""
    uid, email = new_admin()
    h = auth(admin_login(client, email))
    assert client.patch(f"/api/v1/admin/utilisateurs/{uid}", json={"action": "SUSPENDRE"}, headers=h).status_code == 403


def test_refus_pro_exige_motif_et_justificatif(client):
    ha = admin_headers(client)
    pro, hp = new_pro(client, valider=False)
    assert client.patch(f"/api/v1/admin/utilisateurs/{pro}", json={"action": "REFUSER_PRO"}, headers=ha).status_code == 422
    client.patch(f"/api/v1/admin/utilisateurs/{pro}", json={"action": "REFUSER_PRO", "motif": "Numéro d'ordre illisible"}, headers=ha)
    st = client.get("/api/v1/pro/statut-validation", headers=hp).json()
    assert st["motif_refus"] == "Numéro d'ordre illisible"
    # dépôt : contenu vérifié (un faux PDF est refusé)
    bad = client.post("/api/v1/pro/justificatif", files={"fichier": ("x.pdf", b"MZ\x90\x00exe", "application/pdf")}, headers=hp)
    assert bad.status_code == 415
    ok = client.post("/api/v1/pro/justificatif", files={"fichier": ("ordre.pdf", PDF, "application/pdf")}, headers=hp)
    assert ok.status_code == 200
    assert client.get("/api/v1/pro/statut-validation", headers=hp).json()["motif_refus"] is None
    lst = client.get("/api/v1/admin/utilisateurs?a_valider=true", headers=ha).json()["items"]
    assert next(u for u in lst if u["id_utilisateur"] == pro)["a_justificatif"] is True
    f = client.get(f"/api/v1/admin/utilisateurs/{pro}/justificatif", headers=ha)
    assert f.status_code == 200 and f.content.startswith(b"%PDF")
    # un patient ne peut pas lire le justificatif
    _, h = new_patient(client)
    assert client.get(f"/api/v1/admin/utilisateurs/{pro}/justificatif", headers=h).status_code == 403


# ---------------------------------------------------------------- audit, exploitation
def test_audit_export_csv_et_actions(client):
    ha = admin_headers(client)
    assert "CONNEXION" in client.get("/api/v1/admin/audit/actions", headers=ha).json()
    r = client.get("/api/v1/admin/audit/export?action=CONNEXION", headers=ha)
    assert r.status_code == 200 and r.text.lstrip("﻿").startswith("id;date;utilisateur")


def test_notifications_en_echec_et_relance(client):
    ha = admin_headers(client)
    pid, _ = new_patient(client)
    with engine.begin() as c:
        nid = c.execute(text("""INSERT INTO notification (id_utilisateur, canal, type, titre, erreur) VALUES (:u, 'SMS', 'TEST', 'x', 'passerelle KO')
                                RETURNING id_notification"""), {"u": pid}).scalar()
    assert any(n["id_notification"] == str(nid) for n in client.get("/api/v1/admin/notifications/erreurs", headers=ha).json())
    assert client.post(f"/api/v1/admin/notifications/{nid}/relancer", headers=ha).status_code == 200


def test_execution_manuelle_tache(client):
    ha = admin_headers(client)
    r = client.post("/api/v1/admin/taches/escalade/executer", headers=ha)
    assert r.status_code == 200 and "escaladees" in r.json()["resultat"]
    assert client.post("/api/v1/admin/taches/inconnue/executer", headers=ha).status_code == 404


# ---------------------------------------------------------------- règles
def test_simulation_regles(client):
    ha = admin_headers(client)
    r = client.post("/api/v1/admin/regles-alerte/tester", json={"indicateur": "glycemie", "valeur": 0.5}, headers=ha).json()
    retenues = [x["code"] for x in r["resultats"] if x["retenue"]]
    assert retenues == ["GLY_HYPO_SEV"]
    r = client.post("/api/v1/admin/regles-alerte/tester", json={"indicateur": "tension", "valeur": 130, "valeur_secondaire": 112}, headers=ha).json()
    assert [x["code"] for x in r["resultats"] if x["retenue"]] == ["TEN_CRISE"]


def test_validation_medicale_tracee_et_invalidee(client):
    ha = admin_headers(client)
    regle = next(x for x in client.get("/api/v1/admin/regles-alerte", headers=ha).json() if x["code"] == "POIDS_VARIATION")
    v = client.post(f"/api/v1/admin/regles-alerte/{regle['id_regle']}/valider", json={"note": "Dr Ndiaye, endocrinologue"}, headers=ha).json()
    assert v["validee_medicalement"] and v["validee_par"] and v["validee_note"]
    body = {k: v[k] for k in ("code", "libelle", "indicateur", "operateur", "seuil_secondaire", "seuil_min", "seuil_max", "mode_evaluation",
                              "utilise_cible_patient", "nb_consecutif", "fenetre_jours", "gravite", "message_modele", "active")}
    body.update(seuil=6, validee_medicalement=True)
    u = client.put(f"/api/v1/admin/regles-alerte/{regle['id_regle']}", json=body, headers=ha).json()
    assert u["validee_medicalement"] is False and u["validee_par"] is None  # nouveau seuil → revalidation obligatoire
    body["seuil"] = 5
    client.put(f"/api/v1/admin/regles-alerte/{regle['id_regle']}", json=body, headers=ha)


# ---------------------------------------------------------------- annonces & statistiques
def test_annonce_diffusee(client):
    ha = admin_headers(client)
    pid, h = new_patient(client)
    pro, hp = new_pro(client)
    a = client.post("/api/v1/admin/annonces", json={"titre": "Maintenance dimanche", "contenu": "Service indisponible de 2 h à 3 h.", "cible": "PATIENTS"}, headers=ha).json()
    assert a["destinataires"] >= 1
    assert any(n["titre"] == "Maintenance dimanche" for n in client.get("/api/v1/notifications", headers=h).json()["items"])
    assert not any(n["titre"] == "Maintenance dimanche" for n in client.get("/api/v1/notifications", headers=hp).json()["items"])
    assert client.get("/api/v1/admin/annonces", headers=ha).json()[0]["titre"] == "Maintenance dimanche"


def test_statistiques(client):
    ha = admin_headers(client)
    pid, h = new_patient(client)
    gly(client, pid, h, 1.1)
    s = client.get("/api/v1/admin/statistiques", headers=ha).json()
    assert len(s["inscriptions_semaine"]) >= 11 and s["types_diabete"] and "securite" in s


# ---------------------------------------------------------------- sécurité du compte
def test_changement_mot_de_passe(client):
    email, r = register(client)
    t = activate(client, email, r["dev_otp"])
    h = auth(t)
    assert client.post("/api/v1/auth/password/change", json={"ancien_mot_de_passe": "faux1234567", "nouveau_mot_de_passe": "Nouveau12345"}, headers=h).status_code == 400
    assert client.post("/api/v1/auth/password/change", json={"ancien_mot_de_passe": PWD, "nouveau_mot_de_passe": "Nouveau12345"}, headers=h).status_code == 200
    assert client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": "Nouveau12345"}).status_code == 200


def test_ajout_telephone_verifie(client):
    pid, h = new_patient(client)
    tel = f"77{random.randint(1000000, 9999999)}"
    r = client.post("/api/v1/me/telephone", json={"telephone": tel}, headers=h).json()
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert me["telephone"] is None and me["telephone_en_attente"] == "+221" + tel  # pas utilisé avant vérification
    client.post("/api/v1/me/telephone/verifier", json={"code": r["dev_otp"]}, headers=h)
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert me["telephone"] == "+221" + tel and me["telephone_verifie"] is True
    # le numéro vérifié permet la saisie par SMS
    rr = client.post("/api/v1/sms/inbound", json={"from": "+221" + tel, "text": "GLY 1,2"}, headers={"X-SMS-Secret": "dev-sms-secret"}).json()
    assert "enregistrée" in rr["reponse"]


def test_sessions_et_revocation(client):
    email, r = register(client)
    activate(client, email, r["dev_otp"])
    client.cookies.clear()
    t = client.post("/api/v1/auth/login", json={"identifiant": email, "mot_de_passe": PWD}).json()
    h = auth(t)
    s = client.get("/api/v1/auth/sessions", headers=h).json()
    assert len(s) == 2 and sum(x["courante"] for x in s) == 1
    assert client.post("/api/v1/auth/sessions/revoquer", headers=h).json()["revoquees"] == 1
    client.cookies.clear()
