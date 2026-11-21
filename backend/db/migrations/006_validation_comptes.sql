-- Validation de chaque nouveau compte par l'administrateur.
-- A_VALIDER : e-mail / téléphone vérifié, en attente de la validation de l'administrateur.
ALTER TYPE statut_compte ADD VALUE IF NOT EXISTS 'A_VALIDER' AFTER 'EN_ATTENTE';
