# Déploiement de DiabCare 221 — phase de test

Mise en ligne **gratuite**, sans serveur à administrer, en HTTPS, avec envoi réel des codes par e-mail.
Compter environ 45 minutes la première fois. Tout se fait depuis le navigateur.

```
Navigateur ──HTTPS──► Vercel (interface Next.js)  ──/api──►  Render (API FastAPI + tâches planifiées)
                       diabcare221.vercel.app                      │            │
                                                                   ▼            ▼
                                                              Neon (PostgreSQL)  Brevo (e-mails)
```

| Service | Rôle | Offre |
|---|---|---|
| **Neon** | Base de données PostgreSQL | Gratuite |
| **Render** | API + rappels, escalade des alertes | Gratuite (s'endort sans visite, voir étape 6) |
| **Vercel** | Interface web, adresse `xxx.vercel.app` en HTTPS | Gratuite |
| **Brevo** | Envoi des codes et notifications par e-mail | Gratuite (300 e-mails / jour) |

> **Administrateur principal : Seydina.** Chaque nouveau compte patient doit être validé par lui avant de pouvoir
> se connecter ; chaque soignant doit être validé (justificatif) avant d'accéder à un patient. Il reçoit un e-mail
> à chaque nouvelle demande.

Créez les quatre comptes avec **« Continuer avec GitHub »** (compte `rassoul01-byte`) : c'est plus simple.

---

## Étape 1 — Base de données (Neon)

1. neon.tech → **Sign up** avec GitHub.
2. **Create project** : nom `diabcare221`, version PostgreSQL **16**, région **Europe (Frankfurt)**.
3. Sur la page du projet, cliquez **Connect**. Dans la fenêtre :
   - **décochez « Connection pooling »** (important : l'API a besoin d'une connexion directe) ;
   - copiez la chaîne qui commence par `postgresql://…neon.tech/neondb?sslmode=require…`.

Gardez-la de côté : c'est **l'URL de la base**. Les tables sont créées automatiquement au premier démarrage de l'API.

## Étape 2 — E-mails (Brevo)

1. brevo.com → créer un compte gratuit.
2. **Expéditeurs, domaines & IP dédiées → Expéditeurs → Ajouter un expéditeur** : l'adresse qui enverra les e-mails
   (ex. l'adresse Gmail de Seydina). Cliquez sur le lien de vérification reçu dans cette boîte.
3. **SMTP & API → onglet SMTP** : notez **l'identifiant SMTP** (`xxxx@smtp-brevo.com`) et cliquez
   **Générer une nouvelle clé SMTP** (copiez-la tout de suite, elle ne sera plus affichée).

## Étape 3 — API (Render)

1. render.com → **Sign up** avec GitHub, autorisez l'accès au dépôt `diabcare-221`.
2. **New + → Blueprint** → choisissez le dépôt `rassoul01-byte/diabcare-221` → **Connect**.
   Render lit le fichier `render.yaml` et prépare le service `diabcare-api`.
3. Il demande les valeurs suivantes :

| Variable | Valeur |
|---|---|
| `DIABCARE_DATABASE_URL` | l'URL Neon de l'étape 1 |
| `DIABCARE_PUBLIC_URL` | `https://diabcare221.vercel.app` (adresse Vercel prévue à l'étape 4 ; à corriger plus tard si elle diffère) |
| `DIABCARE_CORS_ORIGINS` | `["https://diabcare221.vercel.app"]` |
| `DIABCARE_SMTP_USER` | identifiant SMTP Brevo |
| `DIABCARE_SMTP_PASSWORD` | clé SMTP Brevo |
| `DIABCARE_SMTP_FROM` | `DiabCare 221 <adresse-verifiee-dans-brevo@gmail.com>` |

Les secrets (`DIABCARE_JWT_SECRET`, etc.) sont générés automatiquement par Render.

4. **Apply**. Le premier déploiement prend 3 à 5 minutes. Quand le statut est **Live**, notez l'adresse du service,
   par exemple `https://diabcare-api.onrender.com`. Vérification : ouvrez
   `https://diabcare-api.onrender.com/api/health` → `{"status":"ok",…}`.

## Étape 4 — Interface (Vercel)

1. vercel.com → **Sign up** avec GitHub.
2. **Add New… → Project** → importez `rassoul01-byte/diabcare-221`.
3. Réglages :
   - **Project Name** : `diabcare221` (donne l'adresse `diabcare221.vercel.app`) ;
   - **Root Directory** : cliquez **Edit** et choisissez **`frontend`** ;
   - **Environment Variables** : `API_URL` = l'adresse Render de l'étape 3 (sans `/` final).
4. **Deploy** (2 à 3 minutes). L'application est en ligne sur `https://diabcare221.vercel.app`.

> Si Vercel attribue une autre adresse, reportez-la dans Render (`DIABCARE_PUBLIC_URL` et `DIABCARE_CORS_ORIGINS`,
> onglet **Environment**, puis **Save** : Render redémarre seul).

## Étape 4 bis — Interface sur Hostinger (au lieu de Vercel)

L'hébergement web Hostinger fait tourner l'interface Next.js, **pas** l'API Python ni PostgreSQL :
l'API reste sur Render et la base sur Neon (étapes 1 à 3). Il faut une offre **Business** ou **Cloud**
(les offres Single/Premium n'acceptent pas les applications Node.js).

1. hPanel (compte Hostinger) → **Sites web → Ajouter un site web → Node.js Web App**.
2. **Importer depuis GitHub** → autoriser Hostinger → dépôt `rassoul01-byte/diabcare-221`, branche `main`.
3. Paramètres de build (si Hostinger ne les détecte pas seul) :

| Réglage | Valeur |
|---|---|
| Framework | Next.js |
| Dossier racine (Root directory) | `frontend` |
| Version de Node | 22 (20 minimum) |
| Commande d'installation | `npm ci` |
| Commande de build | `npm run build` |
| Commande de démarrage | `npm start` |

4. **Variables d'environnement** (avant le premier déploiement) :
   - `API_URL` = l'adresse Render de l'étape 3, sans `/` final (ex. `https://diabcare-api.onrender.com`) ;
   - `HOSTINGER` = `1` (fait échouer le build si `API_URL` manque, au lieu d'un site qui ne répond pas).
5. **Déployer**. Hostinger donne une adresse provisoire (ou votre domaine) en HTTPS.
6. Dans Render → `diabcare-api` → **Environment**, remplacer l'adresse Vercel par celle de Hostinger :
   `DIABCARE_PUBLIC_URL` = `https://votre-domaine` et `DIABCARE_CORS_ORIGINS` = `["https://votre-domaine"]`, puis **Save**.

`API_URL` est lue au moment du build : après l'avoir modifiée, relancer un déploiement dans hPanel.
Chaque `git push` sur `main` redéploie l'interface automatiquement.

## Étape 5 — Créer le compte administrateur de Seydina

**Sans terminal (offre gratuite de Render, pas d'onglet Shell)** : Render → `diabcare-api` → **Environment** →
ajouter `DIABCARE_BOOTSTRAP_ADMIN_EMAIL` = l'adresse de Seydina → **Save** (l'API redémarre et crée le compte,
avec un mot de passe aléatoire que personne ne connaît). Puis, sur le site : **Connexion → Mot de passe oublié**,
saisir cette adresse, recopier le code reçu par e-mail et choisir le mot de passe. Un compte existant n'est jamais
modifié par cette variable ; on peut la retirer une fois le compte créé.

**Avec un terminal :**

Dans Render, ouvrez le service **diabcare-api → Shell**, puis tapez (avec l'adresse e-mail de Seydina) :
```bash
python -m scripts.create_admin seydina@exemple.com
```
Le mot de passe est demandé deux fois (10 caractères minimum, au moins une lettre et un chiffre).

> Si l'onglet **Shell** n'est pas disponible sur l'offre gratuite, lancez la même commande depuis un ordinateur
> qui a le projet, en pointant vers Neon :
> ```powershell
> cd backend
> $env:DIABCARE_DATABASE_URL = "URL-NEON-DE-L-ETAPE-1"
> .venv\Scripts\python -m scripts.create_admin seydina@exemple.com
> ```

Connexion sur `https://diabcare221.vercel.app/connexion` : mot de passe, puis code à usage unique reçu par e-mail.

**Ne jamais lancer `seed_demo` sur Neon** : il efface toute la base (il est bloqué en production).

## Étape 6 — Garder l'API éveillée (gratuit)

Sur l'offre gratuite, Render endort l'API après 15 minutes sans visite : la première page met alors ~50 s à
s'afficher et les rappels de prise ne partent pas. Le dépôt contient une tâche GitHub qui l'appelle toutes les
10 minutes ; il suffit de l'activer :

GitHub → dépôt `diabcare-221` → **Settings → Secrets and variables → Actions → onglet Variables → New repository variable**
- Name : `RENDER_API_URL`
- Value : l'adresse Render (ex. `https://diabcare-api.onrender.com`)

Vérification : onglet **Actions → « Maintien en éveil de l'API » → Run workflow** → coche verte.
(Pour un usage régulier, l'offre Render « Starter » à 7 $/mois supprime la mise en veille.)

---

## Faire tester par des professionnels

1. **Le soignant** s'inscrit via « Je suis soignant », saisit le code reçu par e-mail, dépose son justificatif
   (carte de l'Ordre, PDF/JPG/PNG, 4 Mo max).
2. **Seydina** reçoit un e-mail, ouvre **Administration → Comptes → À valider**, consulte le justificatif et clique
   **Valider** (ou **Refuser** avec un motif).
3. **Le patient** s'inscrit depuis l'accueil et saisit son code : il voit « Compte en attente de validation ».
   Seydina le valide (**Valider le compte**) ; le patient reçoit un e-mail et peut se connecter.
4. Le patient invite son soignant (ou l'inverse) et choisit ce qu'il partage.

À savoir pendant le pilote :
- **Pas encore de SMS** : les codes partent par e-mail, donc les testeurs s'inscrivent **avec une adresse e-mail**.
- Les seuils d'alerte sont des valeurs de départ : à faire relire par un médecin dans **Administration → Règles**.
- Le modèle IA est entraîné sur des données synthétiques : à présenter comme une démonstration.
- Les justificatifs sont stockés dans la base (Neon), pas sur le disque de Render.

### Données de santé : précaution indispensable
Pendant la phase de test, **utiliser des patients fictifs ou des volontaires informés** (consentement écrit,
finalité de test expliquée). Avant tout usage avec de vrais patients : déclaration / autorisation auprès de la
**CDP** (loi n° 2008-12), hébergement adapté aux données de santé (Neon, Render et Vercel sont hors du Sénégal :
encadrer le transfert), politique de confidentialité affichée. Faire valider ces points par un juriste.

## Mises à jour

Chaque `git push` sur `main` redéploie automatiquement Render **et** Vercel. Les migrations de la base
s'appliquent seules au démarrage de l'API ; les données sont conservées.

## Sauvegardes

Neon conserve un historique de la base (restauration à un instant donné, 24 h sur l'offre gratuite) :
**Neon → Branches → Restore**. Pour une copie complète en local (outil `pg_dump` de PostgreSQL 16) :
```powershell
pg_dump "URL-NEON" -Fc -f diabcare-sauvegarde.dump
```

## Plus tard : nom de domaine

Vercel → projet → **Settings → Domains → Add** (ex. `diabcare221.sn`), suivre les indications DNS ; puis mettre à
jour `DIABCARE_PUBLIC_URL` et `DIABCARE_CORS_ORIGINS` dans Render, et authentifier le domaine dans Brevo (SPF/DKIM)
pour que les e-mails n'arrivent pas en spam.

## Dépannage

| Symptôme | Où regarder / solution |
|---|---|
| Les codes n'arrivent pas (Render gratuit) | `DIABCARE_SMTP_PORT` doit valoir `2525` : l'offre gratuite de Render bloque les ports 25, 465 et 587. |
| Les codes n'arrivent pas | Render → **Logs**, chercher `EMAIL` : « échec » = identifiants Brevo faux ou expéditeur non vérifié. Vérifier les spams. |
| Page blanche ou « erreur réseau » à la connexion | `API_URL` dans Vercel (adresse Render exacte, sans `/` final), puis **Redeploy** |
| Première page très lente | l'API se réveille (étape 6 non activée) |
| L'API ne démarre pas sur Render | Logs : URL Neon incorrecte, ou URL « pooler » (décocher *Connection pooling*) |
| « Compte en attente de validation » | normal : Seydina doit valider le compte dans l'administration |
| Mot de passe admin perdu / compte verrouillé | relancer `scripts.create_admin` avec la même adresse |

---

## Annexe — Hébergement sur un serveur (VPS)

Pour passer plus tard sur un serveur à soi (Ubuntu, 4 Go de RAM), le dépôt contient une configuration complète
testée : `docker-compose.prod.yml` (HTTPS automatique avec Caddy, sauvegarde quotidienne).
```bash
curl -fsSL https://get.docker.com | sh
git clone https://github.com/rassoul01-byte/diabcare-221.git && cd diabcare-221
bash deploy/init-env.sh                                   # domaine (ou IP.sslip.io), Brevo, secrets aléatoires
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec api python -m scripts.create_admin seydina@exemple.com
```
Sauvegardes dans `./backups` (14 jours). Mise à jour : `git pull` puis la commande `up -d --build`.
