"""Crée (ou réactive) un compte administrateur — à utiliser en production à la place de seed_demo.

    python -m scripts.create_admin admin@exemple.sn [+221771234567]

Le mot de passe est demandé de façon masquée (ou lu dans la variable DIABCARE_ADMIN_PASSWORD).
Les migrations sont appliquées et le modèle IA initial est installé s'il manque. Rien n'est supprimé.
"""
from __future__ import annotations

import getpass
import os
import sys

from sqlalchemy import text

from app.core.config import settings
from app.core.security import hash_password
from app.db.migrate import migrate
from app.db.session import engine
from app.routers.auth import check_password, normalize_phone
from app.services.ml_training import assurer_modele


def main(argv: list[str]) -> int:
    if not argv or "@" not in argv[0]:
        print(__doc__)
        return 2
    email = argv[0].strip().lower()
    tel = normalize_phone(argv[1]) if len(argv) > 1 else None

    pwd = os.environ.get("DIABCARE_ADMIN_PASSWORD")
    if not pwd:
        pwd = getpass.getpass("Mot de passe de l'administrateur : ")
        if pwd != getpass.getpass("Confirmez le mot de passe : "):
            print("Les mots de passe ne correspondent pas.")
            return 1
    try:
        check_password(pwd)
    except ValueError as e:
        print(f"Mot de passe refusé : {e}")
        return 1

    migrate(settings.database_url)
    with engine.begin() as c:
        assurer_modele(c)
        row = c.execute(text("SELECT id_utilisateur, role FROM utilisateur WHERE lower(email)=:e"), {"e": email}).first()
        if row and row.role != "ADMIN":
            print(f"{email} existe déjà avec le rôle {row.role} : choisissez une autre adresse.")
            return 1
        if row:
            c.execute(text("""UPDATE utilisateur SET mot_de_passe_hash=:h, statut='ACTIF', tentatives_echec=0, verrouille_jusqua=NULL,
                              telephone=COALESCE(:t, telephone) WHERE id_utilisateur=:i"""),
                      {"h": hash_password(pwd), "t": tel, "i": row.id_utilisateur})
            print(f"Administrateur {email} réactivé, mot de passe mis à jour.")
        else:
            c.execute(text("""INSERT INTO utilisateur (email, telephone, telephone_verifie, mot_de_passe_hash, role, statut)
                              VALUES (:e, :t, :tv, :h, 'ADMIN', 'ACTIF')"""),
                      {"e": email, "t": tel, "tv": tel is not None, "h": hash_password(pwd)})
            print(f"Administrateur {email} créé.")
        c.execute(text("""INSERT INTO journal_audit (action, entite, details)
                          VALUES ('ADMIN_CREATION_CLI', 'utilisateur', jsonb_build_object('email', CAST(:e AS text)))"""), {"e": email})
    print("Connexion : mot de passe puis code à usage unique envoyé par e-mail.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
