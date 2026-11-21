# DiabCare 221

Plateforme web et mobile (PWA) de suivi des patients diabétiques au Sénégal : mesures, traitements, alertes,
rendez-vous, consentements, IA explicable — utilisable hors-ligne et par SMS.

> Outil d'aide au suivi : il ne remplace pas une consultation, un diagnostic ou une prescription.
> Les seuils cliniques sont des valeurs de départ **à faire valider par des professionnels de santé** (RG-20).

## Sommaire
- [Revue du cahier des charges](docs/REVUE_CAHIER_DES_CHARGES.md) — 40 corrections intégrées
- [Déploiement en production](docs/DEPLOIEMENT.md) — serveur VPS, HTTPS automatique, e-mails Brevo, sauvegardes
- [Architecture](#architecture) · [Démarrage](#démarrage) · [Tests](#tests) · [Couverture fonctionnelle](#couverture-fonctionnelle) · [Sécurité](#sécurité)

## Architecture

```
frontend/  Next.js 15 · React 19 · Tailwind · Recharts · PWA (service worker + IndexedDB)
   │  /api/*  (proxy même origine → cookie httpOnly de rafraîchissement)
backend/   FastAPI · SQLAlchemy Core (SQL paramétré) · Pydantic · Argon2id · JWT
   ├─ app/routers      API REST /api/v1 (OpenAPI : /api/docs)
   ├─ app/services     moteur d'alertes, notifications, traitements, IA, mesures
   ├─ app/jobs         tâches planifiées (APScheduler) : rappels, escalade, oublis, IA nocturne
   └─ db/migrations    MPD PostgreSQL corrigé (triggers métier, audit immuable, vues)
PostgreSQL 16
```

| Choix | Raison |
|---|---|
| SQL explicite (SQLAlchemy Core) plutôt qu'un ORM | Le MPD est riche (triggers, vues, index partiels) : la base reste la source de vérité ; toutes les requêtes sont paramétrées. |
| Règles critiques **aussi** en base | Prescripteur autorisé, chevauchement de RDV, audit en ajout seul, retrait des consentements en fin de suivi : garantis même en cas de bug applicatif. |
| APScheduler (V1) | Moins de composants que Celery + Redis pour une petite équipe ; les tâches sont des fonctions pures, transposables. |
| Régression logistique + contributions linéaires | Interprétable et explication **exacte** (équivalent SHAP pour un modèle linéaire) ; données synthétiques à remplacer avant usage clinique. |
| Jeton d'accès en mémoire, refresh en cookie httpOnly | Le JavaScript ne peut jamais lire le jeton longue durée. |

## Démarrage

### Option A — Docker (recommandé)
```bash
cp .env.example .env            # puis changer les secrets
docker compose up -d --build
docker compose exec api python -m scripts.seed_demo   # données de démonstration (facultatif)
```
Application : http://localhost:3000 · API : http://localhost:8000/api/docs

### Option B — Local sans Docker (Windows / macOS / Linux)
```bash
# 1. Backend
cd backend
python -m venv .venv && . .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
python scripts/devdb.py start                       # PostgreSQL 16 embarqué sur le port 5433
python -m scripts.seed_demo                         # schéma + données de démonstration
uvicorn app.main:app --reload --port 8000

# 2. Frontend (autre terminal)
cd frontend
npm install
npm run dev                                          # http://localhost:3000
```

### Comptes de démonstration
Mot de passe commun : `Diabcare2026`

| Compte | Rôle |
|---|---|
| `awa.diop@demo.sn` | Patiente type 2, déséquilibre récent, observance faible |
| `moussa.fall@demo.sn` | Patient type 1 sous insuline |
| `fatou.sy@demo.sn` | Patiente bien équilibrée |
| `dr.ndiaye@diabcare.sn` | Endocrinologue validée (prescriptrice) |
| `inf.sarr@diabcare.sn` | Infirmier (consulte, conseille, ne prescrit pas) |
| `dr.ba@diabcare.sn` | Médecin **en attente de validation** |
| `admin@diabcare.sn` | Administrateur |

Les administrateurs se connectent en **deux étapes** (mot de passe puis code à usage unique).
En développement, les codes OTP sont affichés à l'écran et les SMS / e-mails simulés sont visibles sur
`GET /api/v1/dev/outbox`. Saisie SMS simulée :
```bash
curl -X POST localhost:8000/api/v1/sms/inbound -H "X-SMS-Secret: dev-sms-secret" \
     -H "Content-Type: application/json" -d '{"from":"+221771112233","text":"GLY 1,05 JEUN"}'
```

## Tests
```bash
cd backend && python -m pytest          # 92 tests : contraintes SQL, auth, accès, alertes, soins, IA, SMS, admin, tâches
cd frontend && npm run typecheck && npm run build
```
La CI GitHub Actions (`.github/workflows/ci.yml`) exécute les deux suites et construit les images Docker.

## Couverture fonctionnelle

| Module | Identifiants | Backend | Interface |
|---|---|---|---|
| Authentification | AUT-01…07 | `routers/auth.py`, `admin.py` | Connexion, inscription, OTP, mot de passe, validation pro |
| Dossier patient | PAT-01…05 | `profils.py`, `dossier.py` | Profil, synthèse, chronologie, export PDF/CSV |
| Glycémie, tension, poids | GLY, TEN, POI | `mesures.py`, `services/alertes.py` | Mesures + graphiques |
| HbA1c, insuline, bilans | HBA, INS, BIL | `mesures.py`, `jobs/taches.py` | Mesures, bilans annuels |
| Alimentation, activité | ALI, ACT | `mesures.py` | Mesures |
| Traitements, prescriptions | TRT, PRE | `traitements.py`, `services/traitements.py` | Traitements, éditeur de prescription |
| Suivi, consentements | SUI, CON | `suivis.py` + triggers | Mes soignants, invitation patient |
| Rendez-vous | RDV | `rendez_vous.py` + trigger RG-13 | Rendez-vous / agenda |
| Alertes, notifications | ALE, NOT | `services/alertes.py`, `services/notifications.py` | Alertes, centre de notifications, préférences |
| Tableau de bord pro | PRO-01…04 | `pro.py` | Espace soignant |
| Administration | ADM-01…05, AUT-06/07 | `admin.py`, `admin_plus.py` | Supervision (sécurité, statistiques, tâches, notifications en échec), comptes (fiche, invitation d'admins, justificatifs, déverrouillage), règles (simulateur, validation médicale tracée), audit (export CSV), annonces, médicaments |
| Sécurité du compte | — | `compte.py`, `auth.py` | Mot de passe, téléphone vérifié par SMS, appareils connectés |
| IA / ML | IAM-01…07 | `services/ml.py`, `ml_training.py` | Carte de risque, modèle IA (admin) |
| Accessibilité | ACC-01…04 | `sync_sms.py` | PWA hors-ligne, SMS, i18n (`src/i18n/fr.json`) |
| Traçabilité | TRA-01…03 | `core/audit.py` + trigger | Journal d'audit, « qui a consulté mes données » |

## Sécurité
- Argon2id, OTP hachés (HMAC), verrouillage 15 min après 5 échecs, anti-énumération.
- Double authentification obligatoire pour les administrateurs ; un administrateur ne voit jamais de données médicales et ne connaît jamais le mot de passe d'un utilisateur (réinitialisation par code).
- Justificatifs professionnels : type vérifié sur le contenu (PDF/JPG/PNG), 5 Mo max, stockés hors racine web, consultation auditée.
- Refresh token rotatif ; réutilisation détectée → révocation de toutes les sessions.
- Contrôle d'accès à trois niveaux (rôle, suivi actif, consentement par portée) ; tout refus est journalisé.
- Journal d'audit en ajout seul (trigger : `UPDATE`, `DELETE`, `TRUNCATE` interdits) ; aucun compte n'est supprimé physiquement (anonymisation).
- En-têtes de sécurité, `Cache-Control: no-store` sur l'API, limitation de débit, CORS restreint.
- À prévoir en production : TLS, chiffrement des volumes, secrets dans un coffre, limitation de débit au reverse-proxy, sauvegardes chiffrées (RPO 24 h), formalités CDP (loi n° 2008-12).

## Limites connues / prochaines étapes
- Passerelle SMS et SMTP réels à brancher (`services/notifications.py`, fonctions `send_sms` / `send_email`).
- Notifications push (Web Push) et interface en wolof.
- Modèle IA à réentraîner sur données réelles pseudonymisées puis valider cliniquement ; MLflow / DVC en phase 2.
