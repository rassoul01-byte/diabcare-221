"""Compléments d'administration (revue v2) : fiche compte, justificatifs, création d'administrateurs, export d'audit,
notifications en échec, exécution de tâches, simulation et validation médicale des règles, annonces, statistiques."""
import csv
import io
from datetime import date
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field

from app.core.audit import audit
from app.core.config import settings
from app.core.deps import DB, Admin
from app.core.errors import Conflict, NotFound
from app.db.session import all_, engine, one, run, scalar
from app.services import alertes as eng
from app.services.notifications import notify

router = APIRouter(prefix="/admin", tags=["Administration"])


class AdminIn(BaseModel):
    email: EmailStr


class ValidationIn(BaseModel):
    note: str | None = Field(default=None, max_length=300, description="Nom / fonction du professionnel ayant validé")


class TestRegleIn(BaseModel):
    indicateur: Literal["glycemie", "tension", "hba1c"]
    valeur: float = Field(gt=0, le=400)
    valeur_secondaire: float | None = Field(default=None, gt=0, le=300, description="Diastolique pour la tension")
    cible_min: float = 0.70
    cible_max: float = 1.80


class AnnonceIn(BaseModel):
    titre: str = Field(min_length=3, max_length=200)
    contenu: str = Field(min_length=3, max_length=1000)
    cible: Literal["TOUS", "PATIENTS", "PROFESSIONNELS"] = "TOUS"
    par_sms: bool = False


# ---------------------------------------------------------------- comptes
@router.get("/utilisateurs/{user_id}", summary="ADM-01 Fiche détaillée d'un compte (sans données médicales)")
def fiche_utilisateur(user_id: UUID, db: DB, admin: Admin):
    u = one(db, """SELECT u.id_utilisateur, u.email, u.telephone, u.telephone_verifie, u.role, u.statut, u.tentatives_echec,
                   u.verrouille_jusqua, coalesce(u.verrouille_jusqua > now(), false) AS verrouille, u.derniere_connexion, u.created_at,
                   p.nom AS patient_nom, p.prenom AS patient_prenom, p.region, p.type_diabete,
                   ps.nom AS pro_nom, ps.prenom AS pro_prenom, ps.categorie, ps.specialite, ps.numero_ordre, ps.structure,
                   ps.valide, ps.valide_le, ps.motif_refus, ps.justificatif_url, ps.justificatif_type, ps.justificatif_depose_le,
                   (ps.justificatif_fichier IS NOT NULL) AS a_justificatif, va.email AS valide_par_email
                   FROM utilisateur u LEFT JOIN patient p ON p.id_patient=u.id_utilisateur
                   LEFT JOIN professionnel_sante ps ON ps.id_professionnel=u.id_utilisateur
                   LEFT JOIN utilisateur va ON va.id_utilisateur = ps.valide_par
                   WHERE u.id_utilisateur=:u""", u=user_id)
    if not u:
        raise NotFound("Utilisateur")
    u["sessions"] = all_(db, """SELECT agent, adresse_ip::text AS ip, created_at, expire_le FROM session_refresh
                                WHERE id_utilisateur=:u AND revoque_le IS NULL AND expire_le > now() ORDER BY created_at DESC""", u=user_id)
    u["activite"] = all_(db, """SELECT action, entite, cree_le, adresse_ip::text AS ip FROM journal_audit
                                WHERE id_utilisateur=:u ORDER BY id_audit DESC LIMIT 30""", u=user_id)
    u["suivis_actifs"] = scalar(db, "SELECT count(*) FROM suivi_patient WHERE (id_patient=:u OR id_professionnel=:u) AND statut='ACTIF'", u=user_id)
    u["echecs_connexion_30j"] = scalar(db, """SELECT count(*) FROM journal_audit WHERE id_utilisateur=:u AND action='ECHEC_CONNEXION'
                                              AND cree_le > now() - interval '30 days'""", u=user_id)
    audit(db, "ADMIN_CONSULTATION_COMPTE", user_id=admin.id, entite="utilisateur", id_entite=user_id, ip=admin.ip)
    return u


@router.get("/utilisateurs/{user_id}/justificatif", summary="AUT-07 Consulter le justificatif d'un professionnel")
def justificatif(user_id: UUID, db: DB, admin: Admin):
    from app.routers.compte import upload_root
    ps = one(db, "SELECT justificatif_fichier, justificatif_type, numero_ordre FROM professionnel_sante WHERE id_professionnel=:u", u=user_id)
    if not ps or not ps["justificatif_fichier"]:
        raise NotFound("Justificatif")
    ext = Path(ps["justificatif_fichier"]).suffix
    nom = f"justificatif-{ps['numero_ordre']}{ext}"
    contenu = scalar(db, "SELECT contenu FROM justificatif_fichier WHERE id_professionnel=:u", u=user_id)
    if contenu is None:  # fichiers déposés avant le stockage en base
        path = upload_root() / ps["justificatif_fichier"]
        if not path.is_file():
            raise NotFound("Fichier")
        contenu = path.read_bytes()
    audit(db, "ADMIN_LECTURE_JUSTIFICATIF", user_id=admin.id, entite="professionnel_sante", id_entite=user_id, ip=admin.ip)
    return Response(content=bytes(contenu), media_type=ps["justificatif_type"],
                    headers={"Content-Disposition": f'inline; filename="{nom}"'})


@router.post("/administrateurs", status_code=201, summary="AUT-06 Créer un compte administrateur (invitation)")
def creer_admin(body: AdminIn, db: DB, admin: Admin):
    from app.core.security import hash_password, new_refresh_token
    from app.routers.auth import _send_otp
    email = body.email.lower()
    if one(db, "SELECT 1 AS x FROM utilisateur WHERE lower(email)=:e", e=email):
        raise Conflict("Un compte existe déjà avec cet e-mail")
    # mot de passe aléatoire connu de personne : l'invité définit le sien avec le code de réinitialisation reçu
    u = one(db, """INSERT INTO utilisateur (email, mot_de_passe_hash, role, statut) VALUES (:e, :h, 'ADMIN', 'ACTIF')
                   RETURNING id_utilisateur, email, telephone, role""", e=email, h=hash_password(new_refresh_token()))
    run(db, "INSERT INTO preference_notification (id_utilisateur) VALUES (:u)", u=u["id_utilisateur"])
    code = _send_otp(db, u, "REINITIALISATION")
    audit(db, "ADMIN_CREATION_ADMINISTRATEUR", user_id=admin.id, entite="utilisateur", id_entite=u["id_utilisateur"],
          details={"email": email}, ip=admin.ip)
    out = {"id_utilisateur": u["id_utilisateur"], "email": email,
           "message": "Invitation envoyée : le nouvel administrateur définit son mot de passe avec le code reçu (« Mot de passe oublié »)."}
    if settings.expose_otp and settings.env != "prod":
        out["dev_otp"] = code
    return out


# ---------------------------------------------------------------- audit
AUDIT_WHERE = """(CAST(:u AS TEXT) IS NULL OR j.id_utilisateur::text = CAST(:u AS TEXT) OR u.email ILIKE '%' || CAST(:u AS TEXT) || '%')
    AND (CAST(:a AS TEXT) IS NULL OR j.action ILIKE '%' || CAST(:a AS TEXT) || '%')
    AND (CAST(:e AS TEXT) IS NULL OR j.entite = CAST(:e AS TEXT))
    AND (CAST(:d AS DATE) IS NULL OR j.cree_le >= CAST(:d AS DATE)) AND (CAST(:f AS DATE) IS NULL OR j.cree_le < CAST(:f AS DATE) + 1)"""


@router.get("/audit/actions", summary="ADM-04 Types d'actions présents dans le journal")
def audit_actions(db: DB, _: Admin):
    return [r["action"] for r in all_(db, "SELECT DISTINCT action FROM journal_audit ORDER BY 1")]


@router.get("/audit/export", summary="ADM-04 Export CSV du journal (mêmes filtres)")
def audit_export(db: DB, admin: Admin, utilisateur: str | None = None, action: str | None = None, entite: str | None = None,
                 debut: date | None = None, fin: date | None = None):
    rows = all_(db, f"""SELECT j.id_audit, j.cree_le, u.email, u.role, j.action, j.entite, j.id_entite, j.adresse_ip::text AS ip,
                        j.details::text AS details FROM journal_audit j LEFT JOIN utilisateur u USING (id_utilisateur)
                        WHERE {AUDIT_WHERE} ORDER BY j.id_audit DESC LIMIT 50000""", u=utilisateur, a=action, e=entite, d=debut, f=fin)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["id", "date", "utilisateur", "role", "action", "entite", "id_entite", "ip", "details"])
    for r in rows:
        w.writerow([r["id_audit"], r["cree_le"].isoformat(), r["email"] or "", r["role"] or "", r["action"], r["entite"] or "",
                    r["id_entite"] or "", r["ip"] or "", r["details"] or ""])
    audit(db, "ADMIN_EXPORT_AUDIT", user_id=admin.id, details={"lignes": len(rows), "action": action, "entite": entite}, ip=admin.ip)
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="audit-diabcare-{date.today()}.csv"'})


# ---------------------------------------------------------------- exploitation
@router.get("/notifications/erreurs", summary="ADM-03 Notifications SMS / e-mail en échec")
def notifications_erreurs(db: DB, _: Admin):
    return all_(db, """SELECT n.id_notification, n.canal, n.type, n.titre, n.erreur, n.programmee_le, u.email, u.telephone
                       FROM notification n JOIN utilisateur u USING (id_utilisateur) WHERE n.erreur IS NOT NULL
                       ORDER BY n.programmee_le DESC LIMIT 100""")


@router.post("/notifications/{notif_id}/relancer", summary="ADM-03 Relancer une notification en échec")
def relancer_notification(notif_id: UUID, db: DB, admin: Admin):
    if not run(db, """UPDATE notification SET erreur=NULL, envoyee_le=NULL, programmee_le=now()
                      WHERE id_notification=:i AND erreur IS NOT NULL""", i=notif_id):
        raise NotFound("Notification en échec")
    audit(db, "ADMIN_RELANCE_NOTIFICATION", user_id=admin.id, entite="notification", id_entite=notif_id, ip=admin.ip)
    return {"message": "Notification replanifiée"}


TACHES = {"notifications": "envoyer_notifications", "escalade": "escalader_alertes", "prises": "traiter_prises",
          "rappels_rdv": "rappels_rdv", "rappels_mesure": "rappels_mesure", "quotidien": "quotidien"}


@router.post("/taches/{nom}/executer", summary="ADM-03 Exécuter une tâche planifiée maintenant")
def executer_tache(nom: str, admin: Admin):
    from app.jobs import taches
    from app.jobs.scheduler import executer
    if nom not in TACHES:
        raise NotFound("Tâche")
    res = executer(nom, getattr(taches, TACHES[nom]))
    with engine.begin() as c:
        audit(c, "ADMIN_EXECUTION_TACHE", user_id=admin.id, details={"tache": nom}, ip=admin.ip)
    return {"tache": nom, "resultat": res}


# ---------------------------------------------------------------- règles
@router.post("/regles-alerte/tester", summary="ADM-02 Simuler les règles sur une valeur (aucune écriture)")
def tester_regles(body: TestRegleIn, db: DB, _: Admin):
    rules = sorted(all_(db, "SELECT * FROM regle_alerte WHERE indicateur=:i ORDER BY code", i=body.indicateur),
                   key=lambda r: -eng.GRAVITE_ORDRE[r["gravite"]])
    out, retenus = [], set()
    for r in rules:
        sens = "bas" if r["operateur"] in ("<", "<=") else "haut"
        seuil = float(r["seuil"]) if r["seuil"] is not None else None
        if body.indicateur == "glycemie" and r["utilise_cible_patient"]:
            seuil = body.cible_min if sens == "bas" else body.cible_max
        if seuil is None:
            ok = False
        elif body.indicateur == "tension":
            d2 = float(r["seuil_secondaire"]) if r["seuil_secondaire"] is not None else 10_000
            ok = eng._compare(r["operateur"], body.valeur, seuil) or (
                body.valeur_secondaire is not None and eng._compare(r["operateur"], body.valeur_secondaire, d2))
        else:
            ok = eng._compare(r["operateur"], body.valeur, seuil)
        retenue = bool(ok and r["active"] and sens not in retenus)
        if retenue:
            retenus.add(sens)
        valeur = f"{int(body.valeur)}/{int(body.valeur_secondaire or 0)} mmHg" if body.indicateur == "tension" else eng._fmt(body.valeur)
        msg = r["message_modele"].replace("{valeur}", valeur).replace("{seuil}", eng._fmt(seuil or 0)).replace("{objectif}", "7")
        out.append({"code": r["code"], "libelle": r["libelle"], "gravite": r["gravite"], "active": r["active"], "seuil_applique": seuil,
                    "declenchee": ok, "retenue": retenue, "message": msg if retenue else None,
                    "remarque": None if r["nb_consecutif"] == 1 else f"exige {r['nb_consecutif']} mesures consécutives"})
    return {"indicateur": body.indicateur, "resultats": out,
            "info": "Une seule alerte par sens (la plus grave) est créée ; anti-doublon d'une heure par règle."}


@router.post("/regles-alerte/{regle_id}/valider", summary="RG-20 Enregistrer la validation médicale d'une règle")
def valider_regle(regle_id: UUID, body: ValidationIn, db: DB, admin: Admin):
    r = one(db, """UPDATE regle_alerte SET validee_medicalement=true, validee_par=:a, validee_le=now(), validee_note=:n
                   WHERE id_regle=:r RETURNING *""", a=admin.id, n=body.note, r=regle_id)
    if not r:
        raise NotFound("Règle")
    audit(db, "REGLE_VALIDATION_MEDICALE", user_id=admin.id, entite="regle_alerte", id_entite=regle_id, details={"note": body.note}, ip=admin.ip)
    return r


# ---------------------------------------------------------------- annonces
@router.get("/annonces", summary="Annonces diffusées")
def annonces(db: DB, _: Admin):
    return all_(db, """SELECT a.*, u.email AS auteur_email FROM annonce a JOIN utilisateur u ON u.id_utilisateur=a.auteur
                       ORDER BY a.cree_le DESC LIMIT 50""")


@router.post("/annonces", status_code=201, summary="Diffuser une annonce (maintenance, information)")
def diffuser(body: AnnonceIn, db: DB, admin: Admin):
    roles = {"TOUS": ["PATIENT", "PROFESSIONNEL"], "PATIENTS": ["PATIENT"], "PROFESSIONNELS": ["PROFESSIONNEL"]}[body.cible]
    dest = all_(db, "SELECT id_utilisateur FROM utilisateur WHERE statut='ACTIF' AND role::text = ANY(:r)", r=roles)
    a = one(db, """INSERT INTO annonce (auteur, titre, contenu, cible, par_sms, destinataires) VALUES (:a, :t, :c, :ci, :s, :n)
                   RETURNING *""", a=admin.id, t=body.titre, c=body.contenu, ci=body.cible, s=body.par_sms, n=len(dest))
    for d in dest:
        notify(db, d["id_utilisateur"], "ANNONCE", body.titre, body.contenu, sms=body.par_sms,
               cle=f"annonce:{a['id_annonce']}:{d['id_utilisateur']}")
    audit(db, "ADMIN_ANNONCE", user_id=admin.id, entite="annonce", id_entite=a["id_annonce"],
          details={"cible": body.cible, "destinataires": len(dest), "sms": body.par_sms}, ip=admin.ip)
    return a


# ---------------------------------------------------------------- statistiques
@router.get("/statistiques", summary="ADM-03 Statistiques agrégées (anonymes)")
def statistiques(db: DB, _: Admin):
    return {
        "inscriptions_semaine": all_(db, """SELECT date_trunc('week', d)::date AS semaine,
            (SELECT count(*) FROM utilisateur u WHERE u.role='PATIENT' AND date_trunc('week', u.created_at) = date_trunc('week', d)) AS patients,
            (SELECT count(*) FROM utilisateur u WHERE u.role='PROFESSIONNEL' AND date_trunc('week', u.created_at) = date_trunc('week', d)) AS professionnels
            FROM generate_series(now() - interval '11 weeks', now(), interval '1 week') d ORDER BY 1"""),
        "regions": all_(db, "SELECT coalesce(region, 'Non renseignée') AS region, count(*) AS n FROM patient GROUP BY 1 ORDER BY 2 DESC"),
        "types_diabete": all_(db, "SELECT type_diabete, count(*) AS n FROM patient GROUP BY 1 ORDER BY 2 DESC"),
        "categories_pro": all_(db, """SELECT categorie, count(*) FILTER (WHERE valide) AS valides, count(*) FILTER (WHERE NOT valide) AS en_attente
                                      FROM professionnel_sante GROUP BY 1 ORDER BY 1"""),
        "sources_mesures_30j": all_(db, """SELECT source, count(*) AS n FROM mesure_glycemie WHERE created_at > now() - interval '30 days'
                                           GROUP BY 1 ORDER BY 2 DESC"""),
        "consentement_ia_pct": scalar(db, "SELECT round(100.0 * avg(consentement_ia::int), 1) FROM patient"),
        "suivis_actifs": scalar(db, "SELECT count(*) FROM suivi_patient WHERE statut='ACTIF'"),
        "securite": {
            "echecs_connexion_24h": scalar(db, "SELECT count(*) FROM journal_audit WHERE action='ECHEC_CONNEXION' AND cree_le > now() - interval '24 hours'"),
            "acces_refuses_24h": scalar(db, "SELECT count(*) FROM journal_audit WHERE action='ACCES_REFUSE' AND cree_le > now() - interval '24 hours'"),
            "reutilisations_jeton_7j": scalar(db, "SELECT count(*) FROM journal_audit WHERE action='REUTILISATION_JETON' AND cree_le > now() - interval '7 days'"),
            "comptes_verrouilles": scalar(db, "SELECT count(*) FROM utilisateur WHERE verrouille_jusqua > now()"),
        },
    }
