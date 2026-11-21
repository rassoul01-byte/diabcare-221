"""Jeu de données de démonstration (comptes fictifs, valeurs synthétiques).

    python -m scripts.seed_demo          (depuis backend/, après les migrations)

Comptes créés (mot de passe commun : Diabcare2026) :
    admin@diabcare.sn              administrateur
    dr.ndiaye@diabcare.sn          endocrinologue validée
    inf.sarr@diabcare.sn           infirmier validé
    dr.ba@diabcare.sn              médecin en attente de validation
    awa.diop@demo.sn               patiente type 2, déséquilibre récent
    moussa.fall@demo.sn            patient type 1 sous insuline
    fatou.sy@demo.sn               patiente bien équilibrée
"""
from __future__ import annotations

import json
import random
from datetime import date, datetime, time, timedelta

from sqlalchemy import text

from app.core.security import hash_password
from app.db.migrate import migrate
from app.db.session import engine
from app.services import alertes as eng
from app.services.ml import predire
from app.services.ml_training import assurer_modele
from app.services.notifications import TZ
from app.services.traitements import generer_prises, snapshot

PWD = "Diabcare2026"
rnd = random.Random(221)


def q(c, sql, **p):
    return c.execute(text(sql), p)


def user(c, email, role, tel=None):
    q(c, "DELETE FROM preference_notification WHERE id_utilisateur IN (SELECT id_utilisateur FROM utilisateur WHERE email=:e)", e=email)
    return q(c, """INSERT INTO utilisateur (email, telephone, telephone_verifie, mot_de_passe_hash, role, statut, derniere_connexion)
                   VALUES (:e, :t, :tv, :h, :r, 'ACTIF', now() - interval '1 day') RETURNING id_utilisateur""",
             e=email, t=tel, tv=tel is not None, h=hash_password(PWD), r=role).scalar()


def pro(c, email, nom, prenom, cat, spec, valide=True, tel=None):
    uid = user(c, email, "PROFESSIONNEL", tel)
    q(c, """INSERT INTO professionnel_sante (id_professionnel, nom, prenom, categorie, specialite, numero_ordre, structure, valide, valide_le)
            VALUES (:i, :n, :p, :cat, :s, :o, :st, :v, CASE WHEN :v THEN now() END)""",
      i=uid, n=nom, p=prenom, cat=cat, s=spec, o=f"SN-{rnd.randint(10000, 99999)}", st="Centre Marc Sankalé — Hôpital Abass Ndao, Dakar", v=valide)
    q(c, "INSERT INTO preference_notification (id_utilisateur) VALUES (:i)", i=uid)
    return uid


def patient(c, email, nom, prenom, naissance, sexe, type_, taille, region, tel, insuline=False):
    uid = user(c, email, "PATIENT", tel)
    q(c, """INSERT INTO patient (id_patient, nom, prenom, date_naissance, sexe, type_diabete, date_diagnostic, taille_cm, region,
            contact_urgence_nom, contact_urgence_tel, sous_insuline, consentement_ia, consentement_ia_le)
            VALUES (:i, :n, :p, :d, :s, :t, :dd, :ta, :r, 'Famille', '+221770000000', :ins, true, now())""",
      i=uid, n=nom, p=prenom, d=naissance, s=sexe, t=type_, dd=date(2016, 3, 1), ta=taille, r=region, ins=insuline)
    q(c, "INSERT INTO preference_notification (id_utilisateur, silence_debut, silence_fin, creneaux_mesure) VALUES (:i, '22:00', '07:00', '{07:30,13:30,20:30}')", i=uid)
    return uid


def lien(c, pid, proid, portees):
    q(c, "INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, statut, date_debut) VALUES (:p, :s, 'PATIENT', 'ACTIF', CURRENT_DATE - 60)", p=pid, s=proid)
    for po in portees:
        q(c, "INSERT INTO consentement (id_patient, id_professionnel, portee, date_octroi) VALUES (:p, :s, :po, now() - interval '59 days')", p=pid, s=proid, po=po)


def historique(c, pid, jours, base, drift, spread, poids, sys):
    ctxs = [("A_JEUN", time(7, 20), -0.1), ("APRES_REPAS", time(14, 30), 0.35), ("COUCHER", time(21, 40), 0.1)]
    for d in range(jours, -1, -1):
        jour = datetime.now(TZ).date() - timedelta(days=d)
        for ctx, h, off in ctxs:
            if rnd.random() < 0.15:
                continue
            le = datetime.combine(jour, h, tzinfo=TZ) + timedelta(minutes=rnd.randint(-25, 25))
            if le > datetime.now(TZ):
                continue
            v = base + off + drift * (jours - d) / jours + rnd.gauss(0, spread)
            q(c, "INSERT INTO mesure_glycemie (id_patient, valeur_g_l, contexte, mesure_le, source) VALUES (:p, :v, :ctx, :l, :s)",
              p=pid, v=round(min(5.8, max(0.35, v)), 2), ctx=ctx, l=le, s="SMS" if rnd.random() < 0.1 else "MANUELLE")
        if d % 3 == 0:
            q(c, "INSERT INTO mesure_tension (id_patient, systolique, diastolique, frequence_cardiaque, mesure_le) VALUES (:p, :s, :d, :f, :l)",
              p=pid, s=int(sys + rnd.gauss(0, 7)), d=int(sys * 0.62 + rnd.gauss(0, 5)), f=rnd.randint(62, 88),
              l=datetime.combine(jour, time(8, 10), tzinfo=TZ))
        if d % 7 == 0:
            q(c, "INSERT INTO mesure_poids (id_patient, poids_kg, mesure_le) VALUES (:p, :w, :l)",
              p=pid, w=round(poids + rnd.gauss(0, 0.4) - 0.02 * (jours - d) / 7, 1), l=datetime.combine(jour, time(7, 0), tzinfo=TZ))
        if rnd.random() < 0.45:
            act = rnd.choice([("Marche rapide", 40, "MODEREE"), ("Football", 60, "INTENSE"), ("Jardinage", 30, "LEGERE"), ("Natation", 45, "MODEREE")])
            q(c, "INSERT INTO activite_physique (id_patient, type_activite, duree_min, intensite, realisee_le) VALUES (:p, :t, :d, :i, :l)",
              p=pid, t=act[0], d=act[1], i=act[2], l=datetime.combine(jour, time(18, 0), tzinfo=TZ))
        for tr, h, desc, g in (("PETIT_DEJEUNER", time(8, 0), "Pain, café Touba", 45), ("DEJEUNER", time(13, 45), "Thiéboudienne", 85),
                               ("DINER", time(20, 30), "Lakh au lait caillé", 55)):
            if rnd.random() < 0.6 and datetime.combine(jour, h, tzinfo=TZ) < datetime.now(TZ):
                q(c, "INSERT INTO repas (id_patient, type_repas, description, glucides_estimes_g, repas_le) VALUES (:p, :t, :d, :g, :l)",
                  p=pid, t=tr, d=desc, g=g + rnd.randint(-10, 15), l=datetime.combine(jour, h, tzinfo=TZ))


def prescription(c, pid, proid, lignes, taux_obs):
    pr = q(c, "INSERT INTO prescription (id_patient, id_professionnel, date_debut, date_fin, notes) VALUES (:p, :s, CURRENT_DATE - 45, CURRENT_DATE + 45, :n) RETURNING id_prescription",
           p=pid, s=proid, n="Contrôle dans 3 mois. Hygiène de vie : marche 30 min/jour.").scalar()
    for nom, dos, poso, dose, horaires in lignes:
        med = q(c, "SELECT id_medicament FROM medicament WHERE nom_commercial=:n AND dosage=:d", n=nom, d=dos).scalar()
        lid = q(c, """INSERT INTO ligne_prescription (id_prescription, id_medicament, posologie, dose_unites, frequence_par_jour, horaires, instructions)
                      VALUES (:p, :m, :po, :du, :f, :h, 'Pendant le repas') RETURNING id_ligne""",
                p=pr, m=med, po=poso, du=dose, f=len(horaires), h=horaires).scalar()
        for d in range(30, 0, -1):
            for h in horaires:
                prevue = datetime.combine(datetime.now(TZ).date() - timedelta(days=d), h, tzinfo=TZ)
                ok = rnd.random() < taux_obs
                q(c, "INSERT INTO prise_traitement (id_ligne, prevue_le, declaree_le, statut, automatique) VALUES (:l, :p, :d, :s, :a)",
                  l=lid, p=prevue, d=prevue + timedelta(minutes=rnd.randint(0, 50)) if ok else None, s="PRISE" if ok else "OUBLIEE", a=not ok)
        if dose:
            for d in range(20, 0, -1):
                q(c, "INSERT INTO dose_insuline (id_patient, id_ligne, type_insuline, unites, injectee_le) VALUES (:p, :l, 'LENTE', :u, :i)",
                  p=pid, l=lid, u=dose + rnd.choice([0, 0, 1, -1, 2]), i=datetime.combine(datetime.now(TZ).date() - timedelta(days=d), time(21, 5), tzinfo=TZ))
    q(c, "UPDATE prescription SET version=1 WHERE id_prescription=:p", p=pr)
    snapshot(c, pr, proid)
    generer_prises(c, pr)


def main() -> None:
    from app.core.config import settings
    if settings.env == "prod":
        raise SystemExit("seed_demo efface toute la base : interdit en production (utilisez scripts.create_admin).")
    migrate(settings.database_url, reset=True)
    with engine.begin() as c:
        assurer_modele(c)
        admin = user(c, "admin@diabcare.sn", "ADMIN")
        q(c, "INSERT INTO preference_notification (id_utilisateur) VALUES (:i)", i=admin)
        dr = pro(c, "dr.ndiaye@diabcare.sn", "Ndiaye", "Aminata", "ENDOCRINOLOGUE", "Endocrinologie — diabétologie", tel="+221776543210")
        inf = pro(c, "inf.sarr@diabcare.sn", "Sarr", "Ibrahima", "INFIRMIER", "Éducation thérapeutique")
        pro(c, "dr.ba@diabcare.sn", "Ba", "Ousmane", "MEDECIN", "Médecine générale", valide=False)
        awa = patient(c, "awa.diop@demo.sn", "Diop", "Awa", date(1968, 5, 14), "F", "TYPE_2", 162, "Dakar", "+221771112233")
        moussa = patient(c, "moussa.fall@demo.sn", "Fall", "Moussa", date(1995, 9, 2), "M", "TYPE_1", 178, "Thiès", "+221772223344", insuline=True)
        fatou = patient(c, "fatou.sy@demo.sn", "Sy", "Fatou", date(1980, 1, 23), "F", "TYPE_2", 168, "Saint-Louis", "+221773334455")
        toutes = ["GLYCEMIE", "TENSION", "POIDS", "HBA1C", "INSULINE", "BILAN", "ALIMENTATION", "ACTIVITE", "TRAITEMENTS", "IA"]
        lien(c, awa, dr, toutes)
        lien(c, moussa, dr, toutes)
        lien(c, fatou, dr, ["GLYCEMIE", "TENSION", "POIDS", "HBA1C", "TRAITEMENTS", "IA"])
        lien(c, awa, inf, ["GLYCEMIE", "ALIMENTATION", "ACTIVITE"])
        historique(c, awa, 45, 1.35, 0.5, 0.3, 78, 142)
        historique(c, moussa, 45, 1.35, 0.15, 0.55, 71, 122)
        historique(c, fatou, 45, 1.1, -0.05, 0.14, 64, 118)
        prescription(c, awa, dr, [("Glucophage", "850 mg", "1 comprimé matin et soir", None, [time(8, 0), time(20, 0)]),
                                  ("Diamicron", "60 mg", "1 comprimé le matin", None, [time(8, 0)])], 0.68)
        prescription(c, moussa, dr, [("Lantus", "100 UI/mL", "18 UI le soir", 18, [time(21, 0)]),
                                     ("NovoRapid", "100 UI/mL", "6 UI avant chaque repas", 6, [time(7, 45), time(13, 15), time(20, 15)])], 0.9)
        prescription(c, fatou, dr, [("Glucophage", "1000 mg", "1 comprimé matin et soir", None, [time(8, 0), time(20, 0)])], 0.95)
        for pid, vals in ((awa, [7.2, 7.6, 8.4]), (moussa, [7.9, 7.5, 7.3]), (fatou, [6.8, 6.6, 6.5])):
            for i, v in enumerate(vals):
                q(c, "INSERT INTO mesure_hba1c (id_patient, valeur_pct, prelevee_le, laboratoire, source) VALUES (:p, :v, :d, 'Laboratoire Bio 24, Dakar', 'LABORATOIRE')",
                  p=pid, v=v, d=date.today() - timedelta(days=90 * (len(vals) - 1 - i) + 10))
        for pid in (awa, moussa, fatou):
            for typ, jours in (("FOND_OEIL", 400), ("PIEDS", 120), ("FONCTION_RENALE", 200), ("BILAN_LIPIDIQUE", 300)):
                d = date.today() - timedelta(days=jours + rnd.randint(-20, 20))
                q(c, "INSERT INTO examen_complication (id_patient, id_professionnel, type_examen, realise_le, resultat, prochaine_echeance) VALUES (:p, :s, :t, :d, 'Normal', :e)",
                  p=pid, s=dr, t=typ, d=d, e=d + timedelta(days=365))
        demain = datetime.combine(date.today() + timedelta(days=1), time(10, 0), tzinfo=TZ)
        q(c, "INSERT INTO rendez_vous (id_patient, id_professionnel, propose_par, debut, fin, motif, lieu_ou_lien, statut) VALUES (:p, :s, 'PROFESSIONNEL', :d, :f, 'Bilan trimestriel', 'Cabinet 12, Hôpital Abass Ndao', 'CONFIRME')",
          p=awa, s=dr, d=demain, f=demain + timedelta(minutes=30))
        auj = datetime.combine(date.today(), time(16, 0), tzinfo=TZ)
        q(c, "INSERT INTO rendez_vous (id_patient, id_professionnel, propose_par, debut, fin, motif, lieu_ou_lien, statut) VALUES (:p, :s, 'PATIENT', :d, :f, 'Ajustement insuline', 'Téléconsultation (lien envoyé par SMS)', 'PROPOSE')",
          p=moussa, s=dr, d=auj + timedelta(days=3), f=auj + timedelta(days=3, minutes=30))
        q(c, "INSERT INTO note_suivi (id_patient, id_professionnel, contenu) VALUES (:p, :s, :t)", p=awa, s=inf,
          t="Bravo pour la régularité des mesures ! Essayez de remplacer le riz blanc du déjeuner par du fonio deux fois par semaine.")
        q(c, "INSERT INTO suivi_patient (id_patient, id_professionnel, initiateur, statut, message) VALUES (:p, :s, 'PATIENT', 'EN_ATTENTE', 'Bonjour, je souhaite être accompagnée pour mon alimentation.')", p=fatou, s=inf)
        # alertes cohérentes avec l'historique
        for pid in (awa, moussa, fatou):
            last = q(c, "SELECT id_mesure, valeur_g_l FROM mesure_glycemie WHERE id_patient=:p ORDER BY mesure_le DESC LIMIT 6", p=pid).all()
            for r in reversed(last):
                eng.evaluer_glycemie(c, pid, r.id_mesure, float(r.valeur_g_l))
            eng.evaluer_tension(c, pid, None)
            eng.evaluer_observance(c, pid)
            eng.evaluer_examens(c, pid)
            try:
                predire(c, pid)
            except Exception as e:  # noqa: BLE001
                print("prédiction", pid, e)
    print(json.dumps({"mot_de_passe": PWD, "comptes": ["admin@diabcare.sn", "dr.ndiaye@diabcare.sn", "inf.sarr@diabcare.sn",
                                                         "dr.ba@diabcare.sn", "awa.diop@demo.sn", "moussa.fall@demo.sn", "fatou.sy@demo.sn"]}, indent=2))


if __name__ == "__main__":
    main()
