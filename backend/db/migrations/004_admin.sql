-- Renforcement de l'administration (revue v2)
-- Double authentification des administrateurs (code à usage unique à la connexion)
ALTER TYPE finalite_otp ADD VALUE IF NOT EXISTS 'CONNEXION';

-- RG-20 : traçabilité de la validation médicale d'une règle
ALTER TABLE regle_alerte ADD COLUMN validee_par UUID REFERENCES utilisateur(id_utilisateur);
ALTER TABLE regle_alerte ADD COLUMN validee_le TIMESTAMPTZ;
ALTER TABLE regle_alerte ADD COLUMN validee_note VARCHAR(300);

-- Annonces de la plateforme (maintenance, information) diffusées par l'administrateur
CREATE TABLE annonce (
  id_annonce   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  auteur       UUID NOT NULL REFERENCES utilisateur(id_utilisateur),
  titre        VARCHAR(200) NOT NULL,
  contenu      TEXT NOT NULL,
  cible        VARCHAR(20) NOT NULL CHECK (cible IN ('TOUS','PATIENTS','PROFESSIONNELS')),
  par_sms      BOOLEAN NOT NULL DEFAULT FALSE,
  destinataires INTEGER NOT NULL DEFAULT 0,
  cree_le      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- AUT-07 : justificatif déposé par le professionnel (fichier stocké hors de la base)
ALTER TABLE professionnel_sante ADD COLUMN justificatif_fichier VARCHAR(200);
ALTER TABLE professionnel_sante ADD COLUMN justificatif_type VARCHAR(50);
ALTER TABLE professionnel_sante ADD COLUMN justificatif_depose_le TIMESTAMPTZ;
ALTER TABLE professionnel_sante ADD COLUMN motif_refus VARCHAR(500);

-- Ajout / changement de numéro : le nouveau numéro n'est utilisé qu'après vérification par code
ALTER TABLE utilisateur ADD COLUMN telephone_en_attente VARCHAR(30);
