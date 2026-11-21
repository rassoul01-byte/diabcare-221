-- Justificatifs professionnels stockés en base (hébergements sans disque persistant : Render, etc.).
-- Table séparée : le contenu binaire n'est jamais renvoyé par les requêtes sur professionnel_sante.
CREATE TABLE justificatif_fichier (
  id_professionnel UUID PRIMARY KEY REFERENCES professionnel_sante(id_professionnel) ON DELETE CASCADE,
  contenu          BYTEA NOT NULL,
  taille           INTEGER NOT NULL CHECK (taille > 0 AND taille <= 10485760),
  cree_le          TIMESTAMPTZ NOT NULL DEFAULT now()
);
