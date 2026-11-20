-- Compléments identifiés pendant le développement (voir revue [R38]-[R40])

-- [R38] Une ligne retirée lors d'une modification de prescription reste en base (historique des prises)
ALTER TABLE ligne_prescription ADD COLUMN active BOOLEAN NOT NULL DEFAULT TRUE;

-- [R39] RG-16 : le consentement IA du patient (traitement de ses données par le modèle) est distinct
-- du consentement IA par professionnel (visibilité du score).
ALTER TABLE patient ADD COLUMN consentement_ia BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE patient ADD COLUMN consentement_ia_le TIMESTAMPTZ;

-- [R40] Clé d'idempotence des rappels planifiés (un rappel donné n'est créé qu'une fois)
ALTER TABLE notification ADD COLUMN cle VARCHAR(160);
CREATE UNIQUE INDEX uq_notification_cle ON notification (cle, canal) WHERE cle IS NOT NULL;

-- Exécutions des tâches planifiées (supervision ADM-03)
CREATE TABLE execution_tache (
  nom          VARCHAR(80) PRIMARY KEY,
  derniere_le  TIMESTAMPTZ NOT NULL DEFAULT now(),
  duree_ms     INTEGER,
  resultat     JSONB,
  erreur       TEXT
);
