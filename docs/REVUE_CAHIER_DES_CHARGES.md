# Revue technique du cahier des charges DiabCare 221 (v1.1)

> Relecture faite avant le développement. Chaque point indique le problème, son impact et la correction retenue
> dans l'implémentation (référence : migrations `backend/db/migrations/*.sql`). Les points marqués **[MÉDICAL]**
> restent à valider par un professionnel de santé ; les points **[JURIDIQUE]** par un juriste.

Gravité : 🔴 bloquant (bug ou contradiction) · 🟠 important (manque fonctionnel) · 🟢 amélioration.

---

## 1. Bugs et contradictions dans le modèle physique (MPD)

| # | Gravité | Constat | Impact | Correction retenue |
|---|---|---|---|---|
| 1 | 🔴 | `journal_audit.id_utilisateur … ON DELETE SET NULL` alors que le trigger `trg_audit_immuable` interdit tout `UPDATE`. | La suppression d'un utilisateur déclenche un `UPDATE` implicite sur l'audit → **erreur, suppression impossible**. | FK sans action (`NO ACTION`) et **jamais de suppression physique** d'utilisateur : statut `SUPPRIME` + anonymisation (cohérent avec la conservation de 5 ans). |
| 2 | 🔴 | `patient … ON DELETE CASCADE` mais `prescription.id_patient` sans cascade ; idem rendez-vous/consentements en cascade. | Comportement incohérent : suppression bloquée ou perte silencieuse d'historique médical. | Suppression logique partout (ADM-01 « supprimer » = statut `SUPPRIME` + anonymisation de l'identité). |
| 3 | 🔴 | `consentement UNIQUE(id_patient, id_professionnel, portee)` alors que RG-04 / CON-02 exigent de **conserver l'historique**. | Un ré-octroi après retrait écrase la ligne : l'historique est perdu. | Une ligne par octroi ; unicité partielle `WHERE date_retrait IS NULL` (un seul consentement *en cours* par portée). |
| 4 | 🔴 | Règles `GLY_HYPER`, `HBA1C_ELEVEE`, `BILAN_RETARD` utilisent `seuil_max` avec l'opérateur `>`, alors que les règles « < » utilisent `seuil_min`. | Sémantique ambiguë, moteur de règles incohérent. | Colonne unique `seuil` pour les opérateurs unaires ; `seuil_min/seuil_max` réservés à `BETWEEN`/`OUTSIDE`. |
| 5 | 🔴 | Une glycémie à 0,50 g/L déclenche **à la fois** `GLY_HYPO` et `GLY_HYPO_SEV`. | Doublon d'alertes, bruit pour le soignant. | Les règles d'un même indicateur et même sens sont évaluées par gravité décroissante : **seule la plus grave** crée une alerte. |
| 6 | 🔴 | TEN-03 : « ≥ 140/90 » et « ≥ 180/110 », mais les règles ne testent que la systolique. | Hypertension diastolique isolée non détectée. | Indicateur `tension` évalué sur systolique **OU** diastolique (seuils `seuil` / `seuil_secondaire`). |
| 7 | 🔴 | RG-13 (pas de chevauchement de RDV confirmés) n'est garanti par aucune contrainte. | Double réservation possible en cas de requêtes concurrentes. | Trigger `verifier_chevauchement_rdv` avec verrou consultatif par professionnel (`pg_advisory_xact_lock`) : sûr sous concurrence, sans extension. |
| 8 | 🔴 | Vue `v_observance_30j` ne compte que `PRISE` ; une prise `RETARDEE` est pourtant **effectuée**. | Observance sous-estimée, fausses alertes OBS_FAIBLE. | Effectuées = `PRISE` + `RETARDEE`. Seules les prises échues (prévue_le ≤ now) entrent au dénominateur. |
| 9 | 🟠 | `CHECK (date_naissance < CURRENT_DATE)` : même défaut d'immuabilité que celui signalé pour `now()`. | Risque lors d'une restauration de sauvegarde. | Contrôle déplacé dans l'API (validation Pydantic). |
| 10 | 🟠 | `v_patients_suivis` expose le niveau de risque IA **sans vérifier le consentement IA**. | Violation de RG-03 / RG-16. | Le niveau de risque n'est renvoyé que si le consentement `IA` est en cours. |

## 2. Manques dans le modèle de données

| # | Gravité | Manque | Correction |
|---|---|---|---|
| 11 | 🔴 | Aucune table pour les **OTP** (AUT-02, 10 min, 3 essais), les **jetons de rafraîchissement** (AUT-04 révocation, ADM-01 « la suspension révoque les sessions ») ni la **réinitialisation de mot de passe** (AUT-05). | Tables `code_otp` (haché, finalité, essais, expiration) et `session_refresh` (jeton haché, révocation). |
| 12 | 🔴 | Impossible de **générer les prises** (RG-11) avec `frequence_par_jour` seul : à quelle heure ? | `ligne_prescription.horaires TIME[]` (ex. `{08:00,20:00}`), cohérent avec la fréquence. |
| 13 | 🔴 | INS-03 (écart > 50 % à la dose prescrite) impossible : la posologie est un texte libre. | `ligne_prescription.dose_unites` numérique (facultatif, obligatoire pour une insuline). |
| 14 | 🔴 | ACC-01 / RG-22 : aucun identifiant pour **détecter les doublons** à la synchronisation. | Colonne `id_client UUID` (générée sur l'appareil) avec unicité partielle par patient → synchronisation **idempotente**. |
| 15 | 🟠 | Aucune table de **préférences de notification** (NOT-05 canaux, plages silencieuses) ni de **créneaux habituels** de mesure (GLY-06). | Table `preference_notification` (canaux, heures silencieuses, créneaux de rappel, langue). |
| 16 | 🟠 | PRE-03 « chaque modification est versionnée » : pas de table de versions. | Table `prescription_version` (instantané JSON + auteur + date). |
| 17 | 🟠 | ADM-02 « règles versionnées » : pas de table de versions. | Table `regle_alerte_version` alimentée par trigger. |
| 18 | 🟠 | L'alerte n'est **pas reliée à la mesure** qui l'a déclenchée. | Impossible de faire la résolution automatique (ALE-04) et d'expliquer l'alerte. | `alerte.indicateur`, `alerte.id_source`, `alerte.valeur`. |
| 19 | 🟠 | AUT-07 : « justificatif fourni » mais aucun champ. | `professionnel_sante.justificatif_url`, `valide_par`, `valide_le`. |
| 20 | 🟠 | ACC-02 : la saisie SMS ne précise pas l'authentification de la passerelle. | Secret partagé (en-tête `X-SMS-Secret`) + numéro **vérifié** obligatoire ; réponse d'accusé. |
| 21 | 🟢 | Pas de champ « commentaire » pour tension / poids / insuline. | Ajouté (utile en consultation). |

## 3. Incohérences fonctionnelles

| # | Gravité | Constat | Décision |
|---|---|---|---|
| 22 | 🔴 | **RG-21** : infirmiers/diététiciens « enregistrent des mesures ou conseils », mais la matrice §7 ne leur donne que « C » sur les mesures et **aucune entité « conseil »** n'existe. Le parcours pro mentionne aussi un « message ». | Ajout d'une entité `note_suivi` (conseil/observation d'un professionnel sur un patient, visible du patient). Les mesures restent saisies par le patient (le pro peut saisir HbA1c et examens, conformément à la matrice). |
| 23 | 🔴 | Portée `TOUT` : contredit RG-23 (INSULINE, HBA1C, BILAN doivent être explicites). | `TOUT` supprimée. L'IHM propose un bouton « tout autoriser » qui crée explicitement chaque portée. |
| 24 | 🟠 | **RG-15** « escalade vers le professionnel *suivant* » : notion non définie (pas d'ordre entre professionnels). | Escalade vers **tous** les professionnels en suivi ACTIF ayant le consentement de la portée concernée. |
| 25 | 🟠 | SUI-04 : à la fin d'un suivi, les consentements restent « accordés ». | La fin (ou le refus) d'un suivi **retire automatiquement** les consentements en cours (traçé). |
| 26 | 🟠 | PAT-03 : cibles personnalisées, mais les règles GLY_HYPO/HYPER ont des seuils fixes. | Les règles non sévères utilisent **les cibles du patient** si elles sont définies (option `utilise_cible_patient`) ; les seuils sévères restent fixes. **[MÉDICAL]** |
| 27 | 🟠 | RG-14 anti-doublon d'1 h : une hypoglycémie sévère répétée dans l'heure ne génère pas de nouvelle alerte. | Conservé, mais une valeur **plus grave** que l'alerte ouverte crée une nouvelle alerte ; la répétition est ajoutée à l'alerte existante (compteur). |
| 28 | 🟠 | RG-11 : 6 h avant de marquer OUBLIEE est long pour des prises 4×/jour. | Délai paramétrable (6 h par défaut), plafonné à l'intervalle entre deux prises. |
| 29 | 🟠 | HBA-03 : seul le professionnel définit l'objectif HbA1c, mais PAT-03 laisse le patient définir ses cibles glycémiques. | Le patient peut proposer ses cibles ; un professionnel suivant (médecin/endocrino) peut les **verrouiller**. |
| 30 | 🟢 | RG-06 : borne basse 0,20 g/L — une glycémie < 0,20 est mesurable (lecteur « LO »). | Conservé mais l'IHM explique comment saisir « LO/HI ». **[MÉDICAL]** |
| 31 | 🟢 | Pas de règle pour la **cétose / glycémie > 2,50 répétée** chez le type 1. | Proposé en évolution. **[MÉDICAL]** |
| 32 | 🟢 | IMC non pertinent pour enfants / grossesse (diabète gestationnel). | IMC affiché avec mention « adulte » ; masqué si < 18 ans. **[MÉDICAL]** |

## 4. Architecture — ajustements

| # | Constat | Décision |
|---|---|---|
| 33 | Celery + Redis pour une équipe de 3–4 personnes : deux composants d'exploitation de plus dès la V1. | V1 : **planificateur intégré (APScheduler)** derrière une interface `jobs/`, transposable vers Celery sans changer la logique métier. |
| 34 | XGBoost + SHAP + MLflow + DVC dès la V1, alors que le §10.4 prévoit d'abord un modèle simple. | V1 : **régression logistique** (scikit-learn) entraînée sur données synthétiques, explicabilité **exacte** par contributions linéaires (équivalent SHAP pour un modèle linéaire). Registre de modèles en base (`modele_ml`). MLflow/DVC en phase 2. |
| 35 | Next.js + PWA hors-ligne : besoin d'un stockage local robuste. | File d'attente **IndexedDB** + Service Worker ; `id_client` UUID pour l'idempotence. |
| 36 | Indicateurs de réussite (§1.3 bis) non mesurés. | Exposés dans la supervision admin (ADM-03). |
| 37 | Pas de stratégie de **i18n** concrète (ACC-03). | Textes externalisés (`frontend/src/i18n/fr.json`), wolof prêt à ajouter. |

## 4 bis. Compléments identifiés pendant le développement

| # | Constat | Décision |
|---|---|---|
| 38 | PRE-03 : modifier une prescription supprimerait des lignes déjà référencées par des prises. | `ligne_prescription.active` : une ligne retirée est désactivée, ses prises futures supprimées, l'historique conservé. |
| 39 | RG-16 parle du « consentement IA » alors que les consentements sont par professionnel. | Deux niveaux : `patient.consentement_ia` (le patient accepte que le modèle traite ses données) **et** portée `IA` par professionnel (visibilité du score). |
| 40 | Rappels planifiés (GLY-06, TRT-05, RDV, BIL-03, HBA-04) : risque de doublons si la tâche tourne deux fois. | Clé d'idempotence `notification.cle` unique. |

## 5. Points à faire valider avant production

- **[MÉDICAL]** tous les seuils de `regle_alerte` (RG-20), l'objectif HbA1c par défaut (7 %), la règle 140/90 × 3.
- **[JURIDIQUE]** loi n° 2008-12, déclaration à la CDP, durée de conservation, hébergement des données de santé.
- **[PRODUIT]** passerelle SMS (opérateur), coût par SMS d'alerte, gestion du wolof.

## 6. Synthèse

Le cahier des charges est solide sur le fond (règles de gestion claires, consentement par portée, audit).
Les corrections portent surtout sur **10 défauts du MPD** (dont 2 qui empêchent purement et simplement la suppression
de comptes et la conservation de l'historique des consentements), **11 manques de modèle** (OTP, sessions, horaires
de prise, idempotence hors-ligne…) et **11 incohérences fonctionnelles**. Toutes sont intégrées dans le code livré.
