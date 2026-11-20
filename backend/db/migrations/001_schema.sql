-- =====================================================================
-- DiabCare 221 — Modèle physique PostgreSQL (version corrigée)
-- Les numéros [R#] renvoient à docs/REVUE_CAHIER_DES_CHARGES.md
-- =====================================================================
-- gen_random_uuid() est natif depuis PostgreSQL 13 : aucune extension requise.

-- ===== Types énumérés =====
CREATE TYPE role_utilisateur     AS ENUM ('PATIENT','PROFESSIONNEL','ADMIN');
CREATE TYPE statut_compte        AS ENUM ('EN_ATTENTE','ACTIF','SUSPENDU','SUPPRIME');
CREATE TYPE type_diabete         AS ENUM ('TYPE_1','TYPE_2','GESTATIONNEL','AUTRE');
CREATE TYPE sexe_patient         AS ENUM ('F','M');
CREATE TYPE contexte_glycemie    AS ENUM ('A_JEUN','AVANT_REPAS','APRES_REPAS','COUCHER','NUIT','AUTRE');
CREATE TYPE type_repas           AS ENUM ('PETIT_DEJEUNER','DEJEUNER','DINER','COLLATION');
CREATE TYPE intensite_activite   AS ENUM ('LEGERE','MODEREE','INTENSE');
CREATE TYPE statut_prise         AS ENUM ('PRISE','OUBLIEE','RETARDEE');
CREATE TYPE statut_prescription  AS ENUM ('ACTIVE','CLOTUREE','ANNULEE');
CREATE TYPE statut_suivi         AS ENUM ('EN_ATTENTE','ACTIF','TERMINE','REFUSE');
CREATE TYPE statut_rdv           AS ENUM ('PROPOSE','CONFIRME','ANNULE','REALISE','MANQUE');
CREATE TYPE statut_alerte        AS ENUM ('OUVERTE','ACQUITTEE','RESOLUE');
CREATE TYPE gravite_alerte       AS ENUM ('INFO','MODEREE','ELEVEE','CRITIQUE');
CREATE TYPE canal_notification   AS ENUM ('IN_APP','SMS','EMAIL','PUSH');
-- [R23] portée TOUT supprimée : INSULINE, HBA1C, BILAN doivent être explicites (RG-23)
CREATE TYPE portee_consentement  AS ENUM ('GLYCEMIE','TENSION','POIDS','ALIMENTATION','ACTIVITE','TRAITEMENTS','IA','HBA1C','INSULINE','BILAN');
CREATE TYPE niveau_risque        AS ENUM ('FAIBLE','MODERE','ELEVE');
CREATE TYPE categorie_professionnel AS ENUM ('MEDECIN','ENDOCRINOLOGUE','INFIRMIER','DIETETICIEN');
CREATE TYPE type_insuline        AS ENUM ('RAPIDE','LENTE','MIXTE','AUTRE');
CREATE TYPE type_examen          AS ENUM ('FOND_OEIL','PIEDS','FONCTION_RENALE','BILAN_LIPIDIQUE','DENTAIRE','AUTRE');
CREATE TYPE finalite_otp         AS ENUM ('ACTIVATION','REINITIALISATION','TELEPHONE');

-- ===== Comptes =====
CREATE TABLE utilisateur (
  id_utilisateur    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email             VARCHAR(255) UNIQUE,
  telephone         VARCHAR(30)  UNIQUE,
  telephone_verifie BOOLEAN NOT NULL DEFAULT FALSE,          -- ACC-02
  mot_de_passe_hash TEXT NOT NULL,
  role              role_utilisateur NOT NULL,
  statut            statut_compte NOT NULL DEFAULT 'EN_ATTENTE',
  tentatives_echec  SMALLINT NOT NULL DEFAULT 0,
  verrouille_jusqua TIMESTAMPTZ,
  derniere_connexion TIMESTAMPTZ,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_contact CHECK (email IS NOT NULL OR telephone IS NOT NULL OR statut = 'SUPPRIME')
);

-- [R11] codes à usage unique (stockés hachés)
CREATE TABLE code_otp (
  id_otp          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_utilisateur  UUID NOT NULL REFERENCES utilisateur(id_utilisateur),
  finalite        finalite_otp NOT NULL,
  code_hash       TEXT NOT NULL,
  essais          SMALLINT NOT NULL DEFAULT 0,
  expire_le       TIMESTAMPTZ NOT NULL,
  utilise_le      TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_otp_user ON code_otp (id_utilisateur, finalite, created_at DESC);

-- [R11] jetons de rafraîchissement révocables
CREATE TABLE session_refresh (
  id_session      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_utilisateur  UUID NOT NULL REFERENCES utilisateur(id_utilisateur),
  jeton_hash      TEXT NOT NULL UNIQUE,
  expire_le       TIMESTAMPTZ NOT NULL,
  revoque_le      TIMESTAMPTZ,
  agent           VARCHAR(255),
  adresse_ip      INET,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_session_user ON session_refresh (id_utilisateur) WHERE revoque_le IS NULL;

-- [R1][R2] pas de ON DELETE CASCADE : les comptes ne sont jamais supprimés physiquement
CREATE TABLE patient (
  id_patient        UUID PRIMARY KEY REFERENCES utilisateur(id_utilisateur),
  nom               VARCHAR(100) NOT NULL,
  prenom            VARCHAR(100) NOT NULL,
  date_naissance    DATE NOT NULL,                           -- [R9] contrôle « passé » dans l'API
  sexe              sexe_patient NOT NULL,
  type_diabete      type_diabete NOT NULL,
  date_diagnostic   DATE,
  taille_cm         NUMERIC(5,1) CHECK (taille_cm BETWEEN 50 AND 250),
  region            VARCHAR(100),
  contact_urgence_nom VARCHAR(150),
  contact_urgence_tel VARCHAR(30),
  glycemie_cible_min NUMERIC(4,2) NOT NULL DEFAULT 0.70,
  glycemie_cible_max NUMERIC(4,2) NOT NULL DEFAULT 1.80,
  cibles_verrouillees_par UUID REFERENCES utilisateur(id_utilisateur), -- [R29]
  hba1c_objectif    NUMERIC(3,1) NOT NULL DEFAULT 7.0 CHECK (hba1c_objectif BETWEEN 4 AND 12),
  sous_insuline     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_cibles CHECK (glycemie_cible_min < glycemie_cible_max
                              AND glycemie_cible_min >= 0.40 AND glycemie_cible_max <= 3.00)
);

CREATE TABLE professionnel_sante (
  id_professionnel  UUID PRIMARY KEY REFERENCES utilisateur(id_utilisateur),
  nom               VARCHAR(100) NOT NULL,
  prenom            VARCHAR(100) NOT NULL,
  categorie         categorie_professionnel NOT NULL,
  specialite        VARCHAR(100) NOT NULL,
  numero_ordre      VARCHAR(50) NOT NULL UNIQUE,
  structure         VARCHAR(150),
  justificatif_url  TEXT,                                    -- [R19]
  valide            BOOLEAN NOT NULL DEFAULT FALSE,
  valide_par        UUID REFERENCES utilisateur(id_utilisateur),
  valide_le         TIMESTAMPTZ,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [R15] préférences de notification et créneaux habituels
CREATE TABLE preference_notification (
  id_utilisateur    UUID PRIMARY KEY REFERENCES utilisateur(id_utilisateur),
  canal_in_app      BOOLEAN NOT NULL DEFAULT TRUE,
  canal_sms         BOOLEAN NOT NULL DEFAULT TRUE,
  canal_email       BOOLEAN NOT NULL DEFAULT TRUE,
  canal_push        BOOLEAN NOT NULL DEFAULT FALSE,
  silence_debut     TIME,                                    -- ex. 22:00
  silence_fin       TIME,                                    -- ex. 07:00
  rappels_mesure    BOOLEAN NOT NULL DEFAULT TRUE,
  creneaux_mesure   TIME[] NOT NULL DEFAULT '{07:30}',       -- GLY-06
  rappels_traitement BOOLEAN NOT NULL DEFAULT TRUE,
  langue            VARCHAR(5) NOT NULL DEFAULT 'fr',
  economie_donnees  BOOLEAN NOT NULL DEFAULT FALSE,          -- ACC-04
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ===== Suivi et consentements =====
CREATE TABLE suivi_patient (
  id_suivi          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient        UUID NOT NULL REFERENCES patient(id_patient),
  id_professionnel  UUID NOT NULL REFERENCES professionnel_sante(id_professionnel),
  initiateur        role_utilisateur NOT NULL,
  statut            statut_suivi NOT NULL DEFAULT 'EN_ATTENTE',
  message           VARCHAR(500),
  date_debut        DATE,
  date_fin          DATE,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_suivi_dates CHECK (date_fin IS NULL OR date_fin >= date_debut)
);
CREATE UNIQUE INDEX uq_suivi_actif ON suivi_patient (id_patient, id_professionnel)
  WHERE statut IN ('EN_ATTENTE','ACTIF');                  -- RG-05
CREATE INDEX idx_suivi_pro ON suivi_patient (id_professionnel, statut);

-- [R3] une ligne par octroi : l'historique est conservé (RG-04)
CREATE TABLE consentement (
  id_consentement   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient        UUID NOT NULL REFERENCES patient(id_patient),
  id_professionnel  UUID NOT NULL REFERENCES professionnel_sante(id_professionnel),
  portee            portee_consentement NOT NULL,
  date_octroi       TIMESTAMPTZ NOT NULL DEFAULT now(),
  date_retrait      TIMESTAMPTZ,
  motif_retrait     VARCHAR(50),                             -- PATIENT | FIN_SUIVI
  CONSTRAINT ck_retrait CHECK (date_retrait IS NULL OR date_retrait >= date_octroi)
);
CREATE UNIQUE INDEX uq_consentement_en_cours ON consentement (id_patient, id_professionnel, portee)
  WHERE date_retrait IS NULL;

-- ===== Mesures (id_client : idempotence de la synchronisation hors-ligne [R14]) =====
CREATE TABLE mesure_glycemie (
  id_mesure    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient   UUID NOT NULL REFERENCES patient(id_patient),
  valeur_g_l   NUMERIC(4,2) NOT NULL CHECK (valeur_g_l BETWEEN 0.20 AND 6.00),
  contexte     contexte_glycemie NOT NULL DEFAULT 'AUTRE',
  mesure_le    TIMESTAMPTZ NOT NULL,
  commentaire  TEXT,
  source       VARCHAR(30) NOT NULL DEFAULT 'MANUELLE' CHECK (source IN ('MANUELLE','SMS','SYNC_HORS_LIGNE','APPAREIL')),
  id_client    UUID,
  supprime     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE mesure_tension (
  id_mesure    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient   UUID NOT NULL REFERENCES patient(id_patient),
  systolique   SMALLINT NOT NULL CHECK (systolique BETWEEN 50 AND 300),
  diastolique  SMALLINT NOT NULL CHECK (diastolique BETWEEN 30 AND 200),
  frequence_cardiaque SMALLINT CHECK (frequence_cardiaque BETWEEN 30 AND 250),
  mesure_le    TIMESTAMPTZ NOT NULL,
  commentaire  TEXT,
  source       VARCHAR(30) NOT NULL DEFAULT 'MANUELLE',
  id_client    UUID,
  supprime     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_sys_dia CHECK (systolique > diastolique)
);
CREATE TABLE mesure_poids (
  id_mesure    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient   UUID NOT NULL REFERENCES patient(id_patient),
  poids_kg     NUMERIC(5,2) NOT NULL CHECK (poids_kg BETWEEN 2 AND 400),
  mesure_le    TIMESTAMPTZ NOT NULL,
  commentaire  TEXT,
  source       VARCHAR(30) NOT NULL DEFAULT 'MANUELLE',
  id_client    UUID,
  supprime     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE repas (
  id_repas     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient   UUID NOT NULL REFERENCES patient(id_patient),
  type_repas   type_repas NOT NULL,
  description  TEXT,
  glucides_estimes_g NUMERIC(5,1) CHECK (glucides_estimes_g >= 0),
  repas_le     TIMESTAMPTZ NOT NULL,
  id_client    UUID,
  supprime     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE activite_physique (
  id_activite  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient   UUID NOT NULL REFERENCES patient(id_patient),
  type_activite VARCHAR(100) NOT NULL,
  duree_min    SMALLINT NOT NULL CHECK (duree_min > 0 AND duree_min <= 1440),
  intensite    intensite_activite NOT NULL,
  realisee_le  TIMESTAMPTZ NOT NULL,
  id_client    UUID,
  supprime     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE mesure_hba1c (
  id_mesure    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient   UUID NOT NULL REFERENCES patient(id_patient),
  valeur_pct   NUMERIC(3,1) NOT NULL CHECK (valeur_pct BETWEEN 3.0 AND 20.0),
  prelevee_le  DATE NOT NULL,
  laboratoire  VARCHAR(150),
  source       VARCHAR(30) NOT NULL DEFAULT 'PATIENT' CHECK (source IN ('PATIENT','PROFESSIONNEL','LABORATOIRE')),
  saisi_par    UUID REFERENCES utilisateur(id_utilisateur),
  supprime     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE examen_complication (
  id_examen    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient   UUID NOT NULL REFERENCES patient(id_patient),
  id_professionnel UUID REFERENCES professionnel_sante(id_professionnel),
  type_examen  type_examen NOT NULL,
  realise_le   DATE NOT NULL,
  resultat     TEXT,
  prochaine_echeance DATE,
  supprime     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_echeance CHECK (prochaine_echeance IS NULL OR prochaine_echeance >= realise_le)
);

CREATE UNIQUE INDEX uq_gly_client ON mesure_glycemie (id_patient, id_client) WHERE id_client IS NOT NULL;
CREATE UNIQUE INDEX uq_ten_client ON mesure_tension  (id_patient, id_client) WHERE id_client IS NOT NULL;
CREATE UNIQUE INDEX uq_poi_client ON mesure_poids    (id_patient, id_client) WHERE id_client IS NOT NULL;
CREATE UNIQUE INDEX uq_rep_client ON repas           (id_patient, id_client) WHERE id_client IS NOT NULL;
CREATE UNIQUE INDEX uq_act_client ON activite_physique (id_patient, id_client) WHERE id_client IS NOT NULL;

CREATE INDEX idx_gly_patient_date ON mesure_glycemie (id_patient, mesure_le DESC) WHERE NOT supprime;
CREATE INDEX idx_ten_patient_date ON mesure_tension  (id_patient, mesure_le DESC) WHERE NOT supprime;
CREATE INDEX idx_poi_patient_date ON mesure_poids    (id_patient, mesure_le DESC) WHERE NOT supprime;
CREATE INDEX idx_repas_patient    ON repas           (id_patient, repas_le DESC)  WHERE NOT supprime;
CREATE INDEX idx_act_patient      ON activite_physique (id_patient, realisee_le DESC) WHERE NOT supprime;
CREATE INDEX idx_hba1c_patient    ON mesure_hba1c (id_patient, prelevee_le DESC) WHERE NOT supprime;
CREATE INDEX idx_examen_patient   ON examen_complication (id_patient, type_examen, realise_le DESC) WHERE NOT supprime;

-- ===== Traitements =====
CREATE TABLE medicament (
  id_medicament  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  nom_commercial VARCHAR(150) NOT NULL,
  dci            VARCHAR(150) NOT NULL,
  forme          VARCHAR(50),
  dosage         VARCHAR(50),
  est_insuline   BOOLEAN NOT NULL DEFAULT FALSE,
  type_insuline  type_insuline,
  actif          BOOLEAN NOT NULL DEFAULT TRUE,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (nom_commercial, dosage, forme)
);

CREATE TABLE prescription (
  id_prescription  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient       UUID NOT NULL REFERENCES patient(id_patient),
  id_professionnel UUID NOT NULL REFERENCES professionnel_sante(id_professionnel),
  id_prescription_precedente UUID REFERENCES prescription(id_prescription),
  date_debut       DATE NOT NULL,
  date_fin         DATE,
  statut           statut_prescription NOT NULL DEFAULT 'ACTIVE',
  notes            TEXT,
  version          INTEGER NOT NULL DEFAULT 1,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_presc_dates CHECK (date_fin IS NULL OR date_fin >= date_debut)
);
CREATE INDEX idx_presc_patient ON prescription (id_patient, statut);
CREATE INDEX idx_presc_pro     ON prescription (id_professionnel, statut);

CREATE TABLE ligne_prescription (
  id_ligne          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_prescription   UUID NOT NULL REFERENCES prescription(id_prescription),
  id_medicament     UUID NOT NULL REFERENCES medicament(id_medicament),
  posologie         VARCHAR(200) NOT NULL,
  dose_unites       NUMERIC(6,1) CHECK (dose_unites > 0),     -- [R13]
  frequence_par_jour SMALLINT NOT NULL CHECK (frequence_par_jour BETWEEN 1 AND 12),
  horaires          TIME[] NOT NULL,                          -- [R12]
  instructions      TEXT,
  duree_jours       SMALLINT CHECK (duree_jours > 0),
  CONSTRAINT ck_horaires CHECK (cardinality(horaires) = frequence_par_jour)
);

-- [R16] versions des prescriptions (PRE-03)
CREATE TABLE prescription_version (
  id_version       BIGSERIAL PRIMARY KEY,
  id_prescription  UUID NOT NULL REFERENCES prescription(id_prescription),
  version          INTEGER NOT NULL,
  contenu          JSONB NOT NULL,
  auteur           UUID REFERENCES utilisateur(id_utilisateur),
  cree_le          TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (id_prescription, version)
);

CREATE TABLE prise_traitement (
  id_prise     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_ligne     UUID NOT NULL REFERENCES ligne_prescription(id_ligne),
  prevue_le    TIMESTAMPTZ NOT NULL,
  declaree_le  TIMESTAMPTZ,
  statut       statut_prise,                                 -- NULL = en attente
  automatique  BOOLEAN NOT NULL DEFAULT FALSE,               -- OUBLIEE posée par le système (RG-11)
  rappel_envoye_le TIMESTAMPTZ,
  relance_envoyee_le TIMESTAMPTZ,
  CONSTRAINT uq_prise UNIQUE (id_ligne, prevue_le)
);
CREATE INDEX idx_prise_attente ON prise_traitement (prevue_le) WHERE statut IS NULL;

CREATE TABLE dose_insuline (
  id_dose       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient    UUID NOT NULL REFERENCES patient(id_patient),
  id_ligne      UUID REFERENCES ligne_prescription(id_ligne),
  type_insuline type_insuline NOT NULL,
  unites        NUMERIC(5,1) NOT NULL CHECK (unites > 0 AND unites <= 200),
  injectee_le   TIMESTAMPTZ NOT NULL,
  commentaire   TEXT,
  id_client     UUID,
  supprime      BOOLEAN NOT NULL DEFAULT FALSE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_insuline_patient ON dose_insuline (id_patient, injectee_le DESC) WHERE NOT supprime;
CREATE UNIQUE INDEX uq_ins_client ON dose_insuline (id_patient, id_client) WHERE id_client IS NOT NULL;

-- [R22] conseils / observations des professionnels (RG-21)
CREATE TABLE note_suivi (
  id_note          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient       UUID NOT NULL REFERENCES patient(id_patient),
  id_professionnel UUID NOT NULL REFERENCES professionnel_sante(id_professionnel),
  contenu          TEXT NOT NULL,
  visible_patient  BOOLEAN NOT NULL DEFAULT TRUE,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_note_patient ON note_suivi (id_patient, created_at DESC);

-- ===== Rendez-vous =====
CREATE TABLE rendez_vous (
  id_rdv           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient       UUID NOT NULL REFERENCES patient(id_patient),
  id_professionnel UUID NOT NULL REFERENCES professionnel_sante(id_professionnel),
  propose_par      role_utilisateur NOT NULL,
  debut            TIMESTAMPTZ NOT NULL,
  fin              TIMESTAMPTZ NOT NULL,
  motif            VARCHAR(255),
  lieu_ou_lien     VARCHAR(255),
  statut           statut_rdv NOT NULL DEFAULT 'PROPOSE',
  rappel_24h_le    TIMESTAMPTZ,
  rappel_2h_le     TIMESTAMPTZ,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_rdv_horaire CHECK (fin > debut)
);
CREATE INDEX idx_rdv_pro_debut ON rendez_vous (id_professionnel, debut);
CREATE INDEX idx_rdv_patient   ON rendez_vous (id_patient, debut);

-- ===== IA / ML =====
CREATE TABLE modele_ml (
  id_modele        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  nom              VARCHAR(100) NOT NULL,
  version          VARCHAR(30) NOT NULL,
  algorithme       VARCHAR(100) NOT NULL,
  parametres       JSONB NOT NULL,          -- coefficients, normalisation, seuils de niveau
  metriques        JSONB,
  mlflow_run_id    VARCHAR(64),
  actif            BOOLEAN NOT NULL DEFAULT FALSE,
  date_deploiement TIMESTAMPTZ,
  CONSTRAINT uq_modele UNIQUE (nom, version)
);
CREATE UNIQUE INDEX uq_modele_actif ON modele_ml (nom) WHERE actif;

CREATE TABLE prediction_risque (
  id_prediction  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient     UUID NOT NULL REFERENCES patient(id_patient),
  id_modele      UUID NOT NULL REFERENCES modele_ml(id_modele),
  score          NUMERIC(4,3) NOT NULL CHECK (score BETWEEN 0 AND 1),
  niveau         niveau_risque NOT NULL,
  facteurs       JSONB NOT NULL,
  variables      JSONB NOT NULL,                           -- IAM-04
  horizon_jours  SMALLINT NOT NULL DEFAULT 30,
  calculee_le    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_pred_patient ON prediction_risque (id_patient, calculee_le DESC);

-- ===== Règles, alertes, notifications =====
-- [R4][R6][R26] sémantique des seuils clarifiée
CREATE TABLE regle_alerte (
  id_regle         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code             VARCHAR(50) NOT NULL UNIQUE,
  libelle          VARCHAR(200) NOT NULL,
  indicateur       VARCHAR(50) NOT NULL CHECK (indicateur IN ('glycemie','tension','poids','hba1c','observance','examen','insuline')),
  operateur        VARCHAR(10) NOT NULL CHECK (operateur IN ('<','<=','>','>=','BETWEEN','OUTSIDE')),
  seuil            NUMERIC(8,2),
  seuil_secondaire NUMERIC(8,2),            -- ex. diastolique pour la tension
  seuil_min        NUMERIC(8,2),
  seuil_max        NUMERIC(8,2),
  mode_evaluation  VARCHAR(20) NOT NULL DEFAULT 'VALEUR' CHECK (mode_evaluation IN ('VALEUR','MOYENNE','VARIATION_PCT','ANCIENNETE_JOURS','ECART_PCT')),
  utilise_cible_patient BOOLEAN NOT NULL DEFAULT FALSE,
  nb_consecutif    SMALLINT NOT NULL DEFAULT 1 CHECK (nb_consecutif >= 1),
  fenetre_jours    SMALLINT CHECK (fenetre_jours > 0),
  gravite          gravite_alerte NOT NULL,
  message_modele   VARCHAR(300) NOT NULL,
  active           BOOLEAN NOT NULL DEFAULT TRUE,
  validee_medicalement BOOLEAN NOT NULL DEFAULT FALSE,    -- RG-20
  version          INTEGER NOT NULL DEFAULT 1,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_seuils CHECK (
    (operateur IN ('BETWEEN','OUTSIDE') AND seuil_min IS NOT NULL AND seuil_max IS NOT NULL AND seuil_min < seuil_max)
    OR (operateur NOT IN ('BETWEEN','OUTSIDE') AND seuil IS NOT NULL))
);

-- [R17] historique des versions de règles (ADM-02)
CREATE TABLE regle_alerte_version (
  id_version  BIGSERIAL PRIMARY KEY,
  id_regle    UUID NOT NULL REFERENCES regle_alerte(id_regle),
  version     INTEGER NOT NULL,
  contenu     JSONB NOT NULL,
  cree_le     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE alerte (
  id_alerte      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_patient     UUID NOT NULL REFERENCES patient(id_patient),
  id_regle       UUID REFERENCES regle_alerte(id_regle),
  id_prediction  UUID REFERENCES prediction_risque(id_prediction),
  indicateur     VARCHAR(50) NOT NULL,                     -- [R18]
  id_source      UUID,
  valeur         NUMERIC(8,2),
  occurrences    INTEGER NOT NULL DEFAULT 1,               -- [R27]
  gravite        gravite_alerte NOT NULL,
  message        TEXT NOT NULL,
  statut         statut_alerte NOT NULL DEFAULT 'OUVERTE',
  declenchee_le  TIMESTAMPTZ NOT NULL DEFAULT now(),
  derniere_occurrence_le TIMESTAMPTZ NOT NULL DEFAULT now(),
  acquittee_par  UUID REFERENCES utilisateur(id_utilisateur),
  acquittee_le   TIMESTAMPTZ,
  resolue_par    UUID REFERENCES utilisateur(id_utilisateur),
  resolue_le     TIMESTAMPTZ,
  escaladee_le   TIMESTAMPTZ,
  relance_patient_le TIMESTAMPTZ,
  CONSTRAINT ck_alerte_origine CHECK (id_regle IS NOT NULL OR id_prediction IS NOT NULL)
);
CREATE INDEX idx_alerte_patient ON alerte (id_patient, statut, declenchee_le DESC);
CREATE INDEX idx_alerte_critique ON alerte (declenchee_le) WHERE statut = 'OUVERTE' AND gravite = 'CRITIQUE';

CREATE TABLE notification (
  id_notification UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  id_utilisateur  UUID NOT NULL REFERENCES utilisateur(id_utilisateur),
  id_alerte       UUID REFERENCES alerte(id_alerte),
  canal           canal_notification NOT NULL,
  type            VARCHAR(50) NOT NULL,
  titre           VARCHAR(200) NOT NULL,
  contenu         TEXT,
  lien            VARCHAR(255),
  lue             BOOLEAN NOT NULL DEFAULT FALSE,
  programmee_le   TIMESTAMPTZ NOT NULL DEFAULT now(),
  envoyee_le      TIMESTAMPTZ,
  erreur          TEXT
);
CREATE INDEX idx_notif_user ON notification (id_utilisateur, lue, programmee_le DESC);
CREATE INDEX idx_notif_a_envoyer ON notification (programmee_le) WHERE envoyee_le IS NULL AND erreur IS NULL;

-- ===== Audit (ajout seul) =====
-- [R1] FK sans action : un utilisateur n'est jamais supprimé physiquement
CREATE TABLE journal_audit (
  id_audit       BIGSERIAL PRIMARY KEY,
  id_utilisateur UUID REFERENCES utilisateur(id_utilisateur),
  action         VARCHAR(80) NOT NULL,
  entite         VARCHAR(80),
  id_entite      UUID,
  id_patient_concerne UUID,                                -- TRA-03 : « qui a consulté mes données »
  details        JSONB,
  adresse_ip     INET,
  cree_le        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_entite    ON journal_audit (entite, id_entite);
CREATE INDEX idx_audit_user_date ON journal_audit (id_utilisateur, cree_le DESC);
CREATE INDEX idx_audit_patient   ON journal_audit (id_patient_concerne, cree_le DESC) WHERE id_patient_concerne IS NOT NULL;
CREATE INDEX idx_audit_action    ON journal_audit (action, cree_le DESC);

-- ===== Triggers =====
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at = now(); RETURN NEW; END; $$ LANGUAGE plpgsql;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['utilisateur','patient','professionnel_sante','suivi_patient',
    'mesure_glycemie','mesure_tension','mesure_poids','repas','activite_physique','mesure_hba1c',
    'examen_complication','dose_insuline','medicament','prescription','rendez_vous','regle_alerte',
    'preference_notification']
  LOOP
    EXECUTE format('CREATE TRIGGER trg_%s_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at()', t, t);
  END LOOP;
END $$;

-- RG-21 / RG-09 : seuls médecins et endocrinologues validés, avec suivi ACTIF, prescrivent
CREATE OR REPLACE FUNCTION verifier_prescripteur() RETURNS trigger AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM professionnel_sante ps JOIN utilisateur u ON u.id_utilisateur = ps.id_professionnel
                 WHERE ps.id_professionnel = NEW.id_professionnel AND ps.valide AND u.statut = 'ACTIF'
                   AND ps.categorie IN ('MEDECIN','ENDOCRINOLOGUE')) THEN
    RAISE EXCEPTION 'Prescripteur non autorisé' USING ERRCODE = 'P0001';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM suivi_patient WHERE id_patient = NEW.id_patient
                 AND id_professionnel = NEW.id_professionnel AND statut = 'ACTIF') THEN
    RAISE EXCEPTION 'Aucun suivi actif entre ce professionnel et ce patient' USING ERRCODE = 'P0001';
  END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_prescription_prescripteur BEFORE INSERT ON prescription
  FOR EACH ROW EXECUTE FUNCTION verifier_prescripteur();

-- [R7] RG-13 garanti en base, y compris sous concurrence : verrou consultatif par professionnel
CREATE OR REPLACE FUNCTION verifier_chevauchement_rdv() RETURNS trigger AS $$
BEGIN
  IF NEW.statut = 'CONFIRME' THEN
    PERFORM pg_advisory_xact_lock(hashtext(NEW.id_professionnel::text));
    IF EXISTS (SELECT 1 FROM rendez_vous r
               WHERE r.id_professionnel = NEW.id_professionnel AND r.statut = 'CONFIRME'
                 AND r.id_rdv <> NEW.id_rdv
                 AND tstzrange(r.debut, r.fin) && tstzrange(NEW.debut, NEW.fin)) THEN
      RAISE EXCEPTION 'Chevauchement avec un rendez-vous confirmé' USING ERRCODE = 'P0002';
    END IF;
  END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_rdv_chevauchement BEFORE INSERT OR UPDATE OF debut, fin, statut ON rendez_vous
  FOR EACH ROW EXECUTE FUNCTION verifier_chevauchement_rdv();

-- Journal d'audit immuable (TRA-02)
CREATE OR REPLACE FUNCTION interdire_modification_audit() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'journal_audit est en ajout seul'; END; $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_audit_immuable BEFORE UPDATE OR DELETE ON journal_audit
  FOR EACH ROW EXECUTE FUNCTION interdire_modification_audit();
CREATE TRIGGER trg_audit_no_truncate BEFORE TRUNCATE ON journal_audit
  FOR EACH STATEMENT EXECUTE FUNCTION interdire_modification_audit();

-- [R17] versionnement automatique des règles
CREATE OR REPLACE FUNCTION versionner_regle() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'UPDATE' THEN NEW.version = OLD.version + 1; END IF;
  INSERT INTO regle_alerte_version (id_regle, version, contenu) VALUES (NEW.id_regle, NEW.version, to_jsonb(NEW));
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_regle_version_upd BEFORE UPDATE ON regle_alerte FOR EACH ROW EXECUTE FUNCTION versionner_regle();
CREATE OR REPLACE FUNCTION versionner_regle_ins() RETURNS trigger AS $$
BEGIN
  INSERT INTO regle_alerte_version (id_regle, version, contenu) VALUES (NEW.id_regle, NEW.version, to_jsonb(NEW));
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_regle_version_ins AFTER INSERT ON regle_alerte FOR EACH ROW EXECUTE FUNCTION versionner_regle_ins();

-- [R25] fin / refus d'un suivi : retrait automatique des consentements en cours
CREATE OR REPLACE FUNCTION retirer_consentements_fin_suivi() RETURNS trigger AS $$
BEGIN
  IF NEW.statut IN ('TERMINE','REFUSE') AND OLD.statut <> NEW.statut THEN
    UPDATE consentement SET date_retrait = now(), motif_retrait = 'FIN_SUIVI'
     WHERE id_patient = NEW.id_patient AND id_professionnel = NEW.id_professionnel AND date_retrait IS NULL;
  END IF;
  RETURN NEW;
END; $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_suivi_fin AFTER UPDATE OF statut ON suivi_patient
  FOR EACH ROW EXECUTE FUNCTION retirer_consentements_fin_suivi();

-- ===== Vues =====
CREATE VIEW v_acces_autorises AS
SELECT c.id_professionnel, c.id_patient, c.portee
FROM consentement c
JOIN suivi_patient s ON s.id_patient = c.id_patient AND s.id_professionnel = c.id_professionnel AND s.statut = 'ACTIF'
JOIN utilisateur u ON u.id_utilisateur = c.id_professionnel AND u.statut = 'ACTIF'
WHERE c.date_retrait IS NULL;

CREATE VIEW v_derniere_glycemie AS
SELECT DISTINCT ON (id_patient) id_patient, valeur_g_l, contexte, mesure_le
FROM mesure_glycemie WHERE NOT supprime ORDER BY id_patient, mesure_le DESC;

CREATE VIEW v_stats_glycemie_30j AS
SELECT g.id_patient, COUNT(*) AS nb_mesures, ROUND(AVG(g.valeur_g_l), 2) AS moyenne_g_l,
       ROUND(100.0 * AVG((g.valeur_g_l BETWEEN p.glycemie_cible_min AND p.glycemie_cible_max)::int), 1) AS pct_dans_cible
FROM mesure_glycemie g JOIN patient p ON p.id_patient = g.id_patient
WHERE NOT g.supprime AND g.mesure_le >= now() - interval '30 days'
GROUP BY g.id_patient;

CREATE VIEW v_derniere_hba1c AS
SELECT DISTINCT ON (id_patient) id_patient, valeur_pct, prelevee_le
FROM mesure_hba1c WHERE NOT supprime ORDER BY id_patient, prelevee_le DESC;

-- [R8] effectuées = PRISE + RETARDEE ; seules les prises échues comptent
CREATE VIEW v_observance_30j AS
SELECT pr.id_patient,
       COUNT(*) FILTER (WHERE pt.statut IN ('PRISE','RETARDEE'))::numeric / NULLIF(COUNT(*), 0) AS taux_observance,
       COUNT(*) AS prises_prevues
FROM prise_traitement pt
JOIN ligne_prescription lp ON lp.id_ligne = pt.id_ligne
JOIN prescription pr ON pr.id_prescription = lp.id_prescription
WHERE pt.prevue_le BETWEEN now() - interval '30 days' AND now()
  AND (pt.statut IS NOT NULL)
GROUP BY pr.id_patient;

CREATE VIEW v_alertes_ouvertes AS
SELECT a.*, p.nom, p.prenom FROM alerte a JOIN patient p USING (id_patient)
WHERE a.statut IN ('OUVERTE','ACQUITTEE');

-- [R10] le niveau de risque n'est exposé qu'avec consentement IA
CREATE VIEW v_patients_suivis AS
SELECT s.id_professionnel, p.id_patient, p.nom, p.prenom, p.type_diabete,
       CASE WHEN EXISTS (SELECT 1 FROM v_acces_autorises va WHERE va.id_patient = p.id_patient
                          AND va.id_professionnel = s.id_professionnel AND va.portee = 'IA')
            THEN (SELECT niveau FROM prediction_risque r WHERE r.id_patient = p.id_patient ORDER BY calculee_le DESC LIMIT 1)
       END AS dernier_niveau_risque,
       (SELECT COUNT(*) FROM alerte a WHERE a.id_patient = p.id_patient AND a.statut = 'OUVERTE') AS alertes_ouvertes
FROM suivi_patient s JOIN patient p ON p.id_patient = s.id_patient
WHERE s.statut = 'ACTIF';
