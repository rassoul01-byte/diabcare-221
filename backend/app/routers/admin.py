"""ADM-01 à ADM-05, AUT-06, AUT-07, IAM-07."""
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, model_validator

from app.core.audit import audit
from app.core.config import settings
from app.core.deps import DB, Admin
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.session import all_, one, run, scalar
from app.services.ml import NAMES
from app.services.notifications import notify

router = APIRouter(prefix="/admin", tags=["Administration"])


class UserAction(BaseModel):
    action: Literal["ACTIVER", "SUSPENDRE", "SUPPRIMER", "VALIDER_PRO", "REFUSER_PRO", "DEVERROUILLER", "REVOQUER_SESSIONS", "REINITIALISER_MDP"]
    motif: str | None = Field(default=None, max_length=500)


class RegleIn(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9_]{3,50}$")
    libelle: str = Field(min_length=3, max_length=200)
    indicateur: Literal["glycemie", "tension", "poids", "hba1c", "observance", "examen", "insuline"]
    operateur: Literal["<", "<=", ">", ">=", "BETWEEN", "OUTSIDE"]
    seuil: float | None = None
    seuil_secondaire: float | None = None
    seuil_min: float | None = None
    seuil_max: float | None = None
    mode_evaluation: Literal["VALEUR", "MOYENNE", "VARIATION_PCT", "ANCIENNETE_JOURS", "ECART_PCT"] = "VALEUR"
    utilise_cible_patient: bool = False
    nb_consecutif: int = Field(1, ge=1, le=20)
    fenetre_jours: int | None = Field(None, gt=0, le=365)
    gravite: Literal["INFO", "MODEREE", "ELEVEE", "CRITIQUE"]
    message_modele: str = Field(min_length=5, max_length=300)
    active: bool = True
    validee_medicalement: bool = False

    @model_validator(mode="after")
    def _s(self):
        if self.operateur in ("BETWEEN", "OUTSIDE"):
            if self.seuil_min is None or self.seuil_max is None or self.seuil_min >= self.seuil_max:
                raise ValueError("Seuils min < max requis pour BETWEEN / OUTSIDE")
        elif self.seuil is None:
            raise ValueError("Le seuil est requis")
        return self


class MedicamentIn(BaseModel):
    nom_commercial: str = Field(min_length=2, max_length=150)
    dci: str = Field(min_length=2, max_length=150)
    forme: str | None = Field(default=None, max_length=50)
    dosage: str | None = Field(default=None, max_length=50)
    est_insuline: bool = False
    type_insuline: Literal["RAPIDE", "LENTE", "MIXTE", "AUTRE"] | None = None
    actif: bool = True


# ---------------------------------------------------------------- comptes
@router.get("/utilisateurs", summary="ADM-01 Lister les comptes")
def utilisateurs(db: DB, _: Admin, role: str | None = None, statut: str | None = None, q: str | None = None,
                 a_valider: bool = False, page: int = Query(1, ge=1), taille: int = Query(30, le=100)):
    where = """(CAST(:r AS TEXT) IS NULL OR u.role::text = CAST(:r AS TEXT)) AND (CAST(:s AS TEXT) IS NULL OR u.statut::text = CAST(:s AS TEXT))
               AND (CAST(:q AS TEXT) IS NULL OR concat_ws(' ', u.email, u.telephone, p.nom, p.prenom, ps.nom, ps.prenom, ps.numero_ordre) ILIKE '%' || CAST(:q AS TEXT) || '%')
               AND (NOT :av OR u.statut='A_VALIDER' OR (ps.id_professionnel IS NOT NULL AND NOT ps.valide AND u.statut='ACTIF'))"""
    params = dict(r=role, s=statut, q=q, av=a_valider)
    base = """FROM utilisateur u LEFT JOIN patient p ON p.id_patient=u.id_utilisateur
              LEFT JOIN professionnel_sante ps ON ps.id_professionnel=u.id_utilisateur"""
    items = all_(db, f"""SELECT u.id_utilisateur, u.email, u.telephone, u.role, u.statut, u.derniere_connexion, u.created_at,
                         coalesce(p.nom, ps.nom) AS nom, coalesce(p.prenom, ps.prenom) AS prenom, ps.categorie, ps.specialite,
                         ps.numero_ordre, ps.structure, ps.justificatif_url, ps.valide, ps.motif_refus,
                         (ps.justificatif_fichier IS NOT NULL) AS a_justificatif, ps.justificatif_depose_le,
                         (u.verrouille_jusqua > now()) AS verrouille
                         {base} WHERE {where} ORDER BY u.created_at DESC LIMIT :l OFFSET :o""", **params, l=taille, o=(page - 1) * taille)
    return {"items": items, "total": scalar(db, f"SELECT count(*) {base} WHERE {where}", **params), "page": page}


def _annoncer_validation(db, u: dict) -> None:
    """Prévient l'utilisateur (e-mail / SMS) que son compte vient d'être validé."""
    from app.services.notifications import send_email, send_sms
    lien = f" Connectez-vous : {settings.public_url}/connexion" if settings.public_url else ""
    texte = f"Bonne nouvelle : votre compte DiabCare 221 a été validé par l'administrateur.{lien}"
    if u["email"]:
        send_email(u["email"], "Votre compte DiabCare 221 est activé", texte)
    if u["telephone"]:
        send_sms(u["telephone"], texte[:300])


@router.patch("/utilisateurs/{user_id}", summary="ADM-01 / AUT-07 Activer, suspendre, supprimer, valider un pro")
def agir_utilisateur(user_id: UUID, body: UserAction, db: DB, admin: Admin):
    if str(user_id) == admin.id:
        raise Forbidden("Vous ne pouvez pas modifier votre propre compte")
    u = one(db, "SELECT * FROM utilisateur WHERE id_utilisateur=:u FOR UPDATE", u=user_id)
    if not u or u["statut"] == "SUPPRIME":
        raise NotFound("Utilisateur")
    avant = {"statut": u["statut"]}
    if body.action == "DEVERROUILLER":
        run(db, "UPDATE utilisateur SET tentatives_echec=0, verrouille_jusqua=NULL WHERE id_utilisateur=:u", u=user_id)
    elif body.action == "REVOQUER_SESSIONS":
        run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_utilisateur=:u AND revoque_le IS NULL", u=user_id)
    elif body.action == "REINITIALISER_MDP":
        # l'administrateur ne connaît jamais le mot de passe : un code de réinitialisation est envoyé à l'utilisateur
        from app.routers.auth import _send_otp
        if not (u["email"] or u["telephone"]):
            raise Invalid("Aucun e-mail ni téléphone pour envoyer le code")
        _send_otp(db, u, "REINITIALISATION")
    elif body.action == "ACTIVER":
        if u["statut"] == "EN_ATTENTE":
            raise Invalid("Le contact de ce compte n'est pas encore vérifié : l'utilisateur doit d'abord saisir son code")
        run(db, "UPDATE utilisateur SET statut='ACTIF', tentatives_echec=0, verrouille_jusqua=NULL WHERE id_utilisateur=:u", u=user_id)
        if u["statut"] == "A_VALIDER":
            _annoncer_validation(db, u)
    elif body.action == "SUSPENDRE":
        run(db, "UPDATE utilisateur SET statut='SUSPENDU' WHERE id_utilisateur=:u", u=user_id)
        run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_utilisateur=:u AND revoque_le IS NULL", u=user_id)  # ADM-01
    elif body.action == "SUPPRIMER":
        # [R1][R2] jamais de suppression physique : anonymisation + conservation de l'audit
        run(db, """UPDATE utilisateur SET statut='SUPPRIME', email=NULL, telephone=NULL, telephone_verifie=false,
                   mot_de_passe_hash='!' WHERE id_utilisateur=:u""", u=user_id)
        run(db, "UPDATE session_refresh SET revoque_le=now() WHERE id_utilisateur=:u AND revoque_le IS NULL", u=user_id)
        run(db, """UPDATE patient SET nom='Anonymisé', prenom='—', contact_urgence_nom=NULL, contact_urgence_tel=NULL WHERE id_patient=:u""", u=user_id)
        run(db, "UPDATE suivi_patient SET statut='TERMINE', date_fin=CURRENT_DATE WHERE (id_patient=:u OR id_professionnel=:u) AND statut IN ('ACTIF','EN_ATTENTE')", u=user_id)
        f = one(db, "SELECT justificatif_fichier FROM professionnel_sante WHERE id_professionnel=:u", u=user_id)
        if f and f["justificatif_fichier"]:
            from app.routers.compte import upload_root
            (upload_root() / f["justificatif_fichier"]).unlink(missing_ok=True)
            run(db, "DELETE FROM justificatif_fichier WHERE id_professionnel=:u", u=user_id)
            run(db, "UPDATE professionnel_sante SET justificatif_fichier=NULL WHERE id_professionnel=:u", u=user_id)
    elif body.action in ("VALIDER_PRO", "REFUSER_PRO"):
        ps = one(db, "SELECT * FROM professionnel_sante WHERE id_professionnel=:u", u=user_id)
        if not ps:
            raise Invalid("Ce compte n'est pas un professionnel")
        if body.action == "VALIDER_PRO":
            if u["statut"] != "ACTIF":
                raise Conflict("Le professionnel doit d'abord vérifier son identité (OTP)")
            run(db, "UPDATE professionnel_sante SET valide=true, valide_par=:a, valide_le=now(), motif_refus=NULL WHERE id_professionnel=:u", a=admin.id, u=user_id)
            notify(db, user_id, "COMPTE", "Compte professionnel validé", "Vous pouvez désormais suivre vos patients.", lien="/pro")
        else:
            if not body.motif:
                raise Invalid("Indiquez le motif du refus : il est communiqué au professionnel", "motif")
            run(db, "UPDATE professionnel_sante SET valide=false, valide_par=:a, valide_le=now(), motif_refus=:m WHERE id_professionnel=:u",
                a=admin.id, m=body.motif, u=user_id)
            notify(db, user_id, "COMPTE", "Validation refusée", body.motif or "Justificatif insuffisant : contactez l'administrateur.")
    audit(db, f"ADMIN_{body.action}", user_id=admin.id, entite="utilisateur", id_entite=user_id,
          details={"avant": avant, "motif": body.motif}, ip=admin.ip)
    return one(db, "SELECT id_utilisateur, email, telephone, role, statut FROM utilisateur WHERE id_utilisateur=:u", u=user_id)


# ---------------------------------------------------------------- règles d'alerte
@router.get("/regles-alerte", summary="ADM-02 Règles de détection")
def regles(db: DB, _: Admin):
    return all_(db, "SELECT * FROM regle_alerte ORDER BY indicateur, CASE gravite WHEN 'CRITIQUE' THEN 0 WHEN 'ELEVEE' THEN 1 WHEN 'MODEREE' THEN 2 ELSE 3 END")


@router.get("/regles-alerte/{regle_id}/versions", summary="ADM-02 Historique des versions")
def regle_versions(regle_id: UUID, db: DB, _: Admin):
    return all_(db, "SELECT version, contenu, cree_le FROM regle_alerte_version WHERE id_regle=:r ORDER BY version DESC", r=regle_id)


@router.post("/regles-alerte", status_code=201, summary="ADM-02 Créer une règle")
def creer_regle(body: RegleIn, db: DB, admin: Admin):
    r = one(db, """INSERT INTO regle_alerte (code, libelle, indicateur, operateur, seuil, seuil_secondaire, seuil_min, seuil_max, mode_evaluation,
                   utilise_cible_patient, nb_consecutif, fenetre_jours, gravite, message_modele, active, validee_medicalement)
                   VALUES (:code, :libelle, :indicateur, :operateur, :seuil, :seuil_secondaire, :seuil_min, :seuil_max, :mode_evaluation,
                   :utilise_cible_patient, :nb_consecutif, :fenetre_jours, :gravite, :message_modele, :active, false) RETURNING *""",
            **body.model_dump())
    audit(db, "REGLE_CREATION", user_id=admin.id, entite="regle_alerte", id_entite=r["id_regle"], details={"apres": body.model_dump()}, ip=admin.ip)
    return r


@router.put("/regles-alerte/{regle_id}", summary="ADM-02 Modifier une règle (versionnée)")
def modifier_regle(regle_id: UUID, body: RegleIn, db: DB, admin: Admin):
    avant = one(db, "SELECT * FROM regle_alerte WHERE id_regle=:r", r=regle_id)
    if not avant:
        raise NotFound("Règle")
    seuils_changes = any(float(avant[k] or 0) != float(getattr(body, k) or 0) for k in ("seuil", "seuil_secondaire", "seuil_min", "seuil_max"))
    d = body.model_dump()
    if seuils_changes and avant["validee_medicalement"]:
        d["validee_medicalement"] = False  # RG-20 : tout nouveau seuil doit être revalidé (via /valider)
    elif not seuils_changes:
        d["validee_medicalement"] = avant["validee_medicalement"] and body.validee_medicalement
    r = one(db, """UPDATE regle_alerte SET code=:code, libelle=:libelle, indicateur=:indicateur, operateur=:operateur, seuil=:seuil,
                   seuil_secondaire=:seuil_secondaire, seuil_min=:seuil_min, seuil_max=:seuil_max, mode_evaluation=:mode_evaluation,
                   utilise_cible_patient=:utilise_cible_patient, nb_consecutif=:nb_consecutif, fenetre_jours=:fenetre_jours, gravite=:gravite,
                   message_modele=:message_modele, active=:active, validee_medicalement=:validee_medicalement,
                   validee_par = CASE WHEN :validee_medicalement THEN validee_par END,
                   validee_le = CASE WHEN :validee_medicalement THEN validee_le END WHERE id_regle=:id RETURNING *""",
            **d, id=regle_id)
    audit(db, "REGLE_MODIFICATION", user_id=admin.id, entite="regle_alerte", id_entite=regle_id, details={"avant": avant, "apres": d}, ip=admin.ip)
    return r


# ---------------------------------------------------------------- audit & supervision
@router.get("/audit", summary="ADM-04 Journal d'audit")
def journal(db: DB, _: Admin, utilisateur: str | None = None, action: str | None = None, entite: str | None = None,
            debut: date | None = None, fin: date | None = None, page: int = Query(1, ge=1), taille: int = Query(50, le=200)):
    where = """(CAST(:u AS TEXT) IS NULL OR j.id_utilisateur::text = CAST(:u AS TEXT) OR u.email ILIKE '%' || CAST(:u AS TEXT) || '%')
               AND (CAST(:a AS TEXT) IS NULL OR j.action ILIKE '%' || CAST(:a AS TEXT) || '%')
               AND (CAST(:e AS TEXT) IS NULL OR j.entite = CAST(:e AS TEXT))
               AND (CAST(:d AS DATE) IS NULL OR j.cree_le >= CAST(:d AS DATE)) AND (CAST(:f AS DATE) IS NULL OR j.cree_le < CAST(:f AS DATE) + 1)"""
    p = dict(u=utilisateur, a=action, e=entite, d=debut, f=fin)
    items = all_(db, f"""SELECT j.id_audit, j.cree_le, j.action, j.entite, j.id_entite, j.details, j.adresse_ip::text AS ip,
                         u.email, u.role FROM journal_audit j LEFT JOIN utilisateur u USING (id_utilisateur)
                         WHERE {where} ORDER BY j.id_audit DESC LIMIT :l OFFSET :o""", **p, l=taille, o=(page - 1) * taille)
    return {"items": items, "total": scalar(db, f"SELECT count(*) FROM journal_audit j LEFT JOIN utilisateur u USING (id_utilisateur) WHERE {where}", **p)}


@router.get("/supervision", summary="ADM-03 Supervision et indicateurs de réussite (§1.3 bis)")
def supervision(db: DB, _: Admin):
    comptes = all_(db, "SELECT role, statut, count(*) AS n FROM utilisateur GROUP BY 1, 2 ORDER BY 1, 2")
    actifs_30j = scalar(db, "SELECT count(*) FROM utilisateur WHERE derniere_connexion >= now() - interval '30 days'")
    mesures_jour = all_(db, """SELECT d::date AS jour, (SELECT count(*) FROM mesure_glycemie g WHERE g.created_at::date = d::date) AS glycemies,
                               (SELECT count(*) FROM mesure_tension t WHERE t.created_at::date = d::date) AS tensions
                               FROM generate_series(CURRENT_DATE - 13, CURRENT_DATE, interval '1 day') d ORDER BY 1""")
    alertes = all_(db, "SELECT gravite, statut, count(*) AS n FROM alerte WHERE declenchee_le >= now() - interval '30 days' GROUP BY 1, 2")
    notif = one(db, """SELECT count(*) FILTER (WHERE envoyee_le IS NULL AND erreur IS NULL AND programmee_le <= now()) AS en_attente,
                       count(*) FILTER (WHERE erreur IS NOT NULL) AS en_erreur, count(*) FILTER (WHERE envoyee_le >= now() - interval '24 hours') AS envoyees_24h
                       FROM notification WHERE canal <> 'IN_APP'""")
    pat_actifs = scalar(db, "SELECT count(*) FROM patient p JOIN utilisateur u ON u.id_utilisateur=p.id_patient WHERE u.statut='ACTIF'")
    reguliers = scalar(db, """SELECT count(*) FROM (SELECT id_patient FROM mesure_glycemie WHERE NOT supprime AND mesure_le >= now() - interval '7 days'
                              GROUP BY 1 HAVING count(*) >= 3) x""")
    obs_med = scalar(db, "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY taux_observance) FROM v_observance_30j WHERE prises_prevues >= 6")
    delai = scalar(db, """SELECT round(avg(extract(epoch FROM a.declenchee_le - g.created_at))::numeric, 3) FROM alerte a
                          JOIN mesure_glycemie g ON g.id_mesure = a.id_source WHERE a.declenchee_le >= now() - interval '30 days'""")
    taches = all_(db, "SELECT * FROM execution_tache ORDER BY nom")
    return {
        "comptes": comptes, "utilisateurs_actifs_30j": actifs_30j, "mesures_par_jour": mesures_jour, "alertes_30j": alertes,
        "notifications": notif, "taches": taches,
        "services": {"base": "ok", "planificateur": "ok" if any(t["derniere_le"] for t in taches) else "inconnu"},
        "indicateurs": {
            "patients_actifs": pat_actifs,
            "pct_patients_3_mesures_semaine": round(reguliers / pat_actifs * 100, 1) if pat_actifs else None, "cible_pct_3_mesures": 60,
            "observance_mediane": round(float(obs_med), 3) if obs_med is not None else None, "cible_observance": 0.8,
            "delai_moyen_creation_alerte_s": float(delai) if delai is not None else None, "cible_delai_alerte_s": 5,
        },
    }


# ---------------------------------------------------------------- médicaments
@router.get("/medicaments", summary="ADM-05 Catalogue complet")
def medicaments(db: DB, _: Admin):
    return all_(db, "SELECT * FROM medicament ORDER BY actif DESC, nom_commercial, dosage")


@router.post("/medicaments", status_code=201, summary="ADM-05 Ajouter")
def ajouter_medicament(body: MedicamentIn, db: DB, admin: Admin):
    m = one(db, """INSERT INTO medicament (nom_commercial, dci, forme, dosage, est_insuline, type_insuline, actif)
                   VALUES (:nom_commercial, :dci, :forme, :dosage, :est_insuline, :type_insuline, :actif) RETURNING *""", **body.model_dump())
    audit(db, "MEDICAMENT_CREATION", user_id=admin.id, entite="medicament", id_entite=m["id_medicament"], details=body.model_dump(), ip=admin.ip)
    return m


@router.put("/medicaments/{med_id}", summary="ADM-05 Modifier / désactiver")
def modifier_medicament(med_id: UUID, body: MedicamentIn, db: DB, admin: Admin):
    avant = one(db, "SELECT * FROM medicament WHERE id_medicament=:m", m=med_id)
    if not avant:
        raise NotFound("Médicament")
    m = one(db, """UPDATE medicament SET nom_commercial=:nom_commercial, dci=:dci, forme=:forme, dosage=:dosage, est_insuline=:est_insuline,
                   type_insuline=:type_insuline, actif=:actif WHERE id_medicament=:id RETURNING *""", **body.model_dump(), id=med_id)
    audit(db, "MEDICAMENT_MODIFICATION", user_id=admin.id, entite="medicament", id_entite=med_id, details={"avant": avant, "apres": body.model_dump()}, ip=admin.ip)
    return m


# ---------------------------------------------------------------- IA (IAM-07)
@router.get("/modeles", summary="IAM-07 Modèles, performances et dérive")
def modeles(db: DB, _: Admin):
    mods = all_(db, "SELECT id_modele, nom, version, algorithme, metriques, actif, date_deploiement, parametres FROM modele_ml ORDER BY date_deploiement DESC")
    actif = next((m for m in mods if m["actif"]), None)
    derive = None
    if actif:
        rows = all_(db, "SELECT variables FROM prediction_risque WHERE id_modele=:m AND calculee_le >= now() - interval '30 days'", m=actif["id_modele"])
        p = actif["parametres"]
        if rows:
            derive = []
            for i, name in enumerate(NAMES):
                vals = [float(r["variables"][name]) for r in rows if r["variables"].get(name) is not None]
                if vals:
                    z = (sum(vals) / len(vals) - p["means"][i]) / (p["stds"][i] or 1)
                    derive.append({"variable": name, "moyenne_production": round(sum(vals) / len(vals), 2),
                                   "moyenne_entrainement": round(p["means"][i], 2), "ecart_z": round(z, 2), "alerte": abs(z) > 1})
        repartition = all_(db, "SELECT niveau, count(*) AS n FROM prediction_risque WHERE calculee_le >= now() - interval '30 days' GROUP BY 1")
        actif = {**actif, "repartition_30j": repartition, "nb_predictions_30j": len(rows)}
    for m in mods:
        m.pop("parametres", None)
    if actif:
        actif.pop("parametres", None)
    return {"modeles": mods, "actif": actif, "derive": derive}


@router.post("/modeles/reentrainer", summary="IAM-07 Réentraîner et activer une nouvelle version")
def reentrainer(db: DB, admin: Admin):
    from app.services.ml_training import enregistrer_modele, entrainer
    n = scalar(db, "SELECT count(*) FROM modele_ml WHERE nom='risque_desequilibre'")
    m = enregistrer_modele(db, entrainer(seed=221 + n), version=f"1.{n}.0")
    audit(db, "MODELE_DEPLOIEMENT", user_id=admin.id, entite="modele_ml", id_entite=m["id_modele"], details={"version": m["version"]}, ip=admin.ip)
    return m
