"""Création du premier administrateur au démarrage, quand l'hébergeur n'offre pas de terminal.

Activée par DIABCARE_BOOTSTRAP_ADMIN_EMAIL. Le compte est créé avec un mot de passe aléatoire que personne
ne connaît : l'administrateur choisit le sien via « Mot de passe oublié » (code envoyé à cette adresse).
Un compte existant n'est jamais modifié.
"""
from __future__ import annotations

import logging
import secrets

from sqlalchemy import text

from app.core.security import hash_password
from app.db.session import engine

log = logging.getLogger("bootstrap")


def creer_admin_initial(email: str) -> bool:
    """Crée l'administrateur s'il n'existe pas. Renvoie True si un compte a été créé."""
    email = email.strip().lower()
    if "@" not in email:
        log.warning("DIABCARE_BOOTSTRAP_ADMIN_EMAIL ignorée : adresse invalide")
        return False
    with engine.begin() as c:
        row = c.execute(text("SELECT role FROM utilisateur WHERE lower(email)=:e"), {"e": email}).first()
        if row:
            if row.role != "ADMIN":
                log.warning("DIABCARE_BOOTSTRAP_ADMIN_EMAIL ignorée : %s existe déjà avec le rôle %s", email, row.role)
            return False
        c.execute(text("""INSERT INTO utilisateur (email, mot_de_passe_hash, role, statut)
                          VALUES (:e, :h, 'ADMIN', 'ACTIF')"""),
                  {"e": email, "h": hash_password(secrets.token_urlsafe(32))})
        c.execute(text("""INSERT INTO journal_audit (action, entite, details)
                          VALUES ('ADMIN_CREATION_DEMARRAGE', 'utilisateur', jsonb_build_object('email', CAST(:e AS text)))"""),
                  {"e": email})
    log.info("Administrateur initial %s créé : définir le mot de passe via « Mot de passe oublié »", email)
    return True
