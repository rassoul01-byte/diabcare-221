# Déploiement de DiabCare 221 (phase de test avec des professionnels)

Ce guide met l'application en ligne sur un serveur, en HTTPS, avec envoi réel des codes par e-mail
et sauvegarde quotidienne de la base. Compter environ 45 minutes la première fois.

```
Internet ──HTTPS──► Caddy (80/443, certificat automatique)
                      └─► web (Next.js) ──► api (FastAPI) ──► db (PostgreSQL 16)
                                             worker (tâches planifiées)   backup (sauvegarde quotidienne)
```
Seul Caddy est exposé ; la base, l'API et l'interface ne sont joignables que sur le réseau interne Docker.

---

## 1. Ce qu'il faut avant de commencer

| Élément | Recommandation | Coût indicatif |
|---|---|---|
| Serveur VPS | Ubuntu 24.04, **2 vCPU, 4 Go de RAM**, 40 Go de disque (Hetzner CX22, DigitalOcean, OVH…) | 5 à 10 € / mois |
| Envoi d'e-mails | Compte **Brevo** (gratuit jusqu'à 300 e-mails / jour) | 0 € |
| Nom de domaine | Facultatif au début : l'adresse `<IP>.sslip.io` fonctionne en HTTPS | ~10 € / an plus tard |

> 2 Go de RAM ne suffisent pas pour construire l'interface : prendre 4 Go.

## 2. Préparer Brevo (envoi des codes)

1. Créer un compte sur brevo.com.
2. **Expéditeurs, domaines & IP dédiées → Expéditeurs → Ajouter un expéditeur** : saisir l'adresse qui enverra
   les e-mails (ex. `diabcare221@gmail.com`) et cliquer sur le lien de vérification reçu.
3. **SMTP & API → onglet SMTP** : noter l'**identifiant** (`xxxx@smtp-brevo.com`) et générer une **clé SMTP**.

Garder ces trois informations : adresse d'expéditeur, identifiant, clé SMTP.

## 3. Installer le serveur

Se connecter au serveur (l'hébergeur fournit l'IP et le mot de passe ou la clé SSH) :
```bash
ssh root@IP_DU_SERVEUR
```

Installer Docker et ouvrir uniquement les ports nécessaires :
```bash
curl -fsSL https://get.docker.com | sh
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
```

Récupérer le projet :
```bash
git clone https://github.com/rassoul01-byte/diabcare-221.git
cd diabcare-221
```

## 4. Configurer

```bash
bash deploy/init-env.sh
```
Le script propose l'adresse `xx-xx-xx-xx.sslip.io` (Entrée pour l'accepter), demande les informations Brevo,
puis crée le fichier `.env` avec des secrets aléatoires (mot de passe de la base, clé des jetons).
Ce fichier reste sur le serveur : ne jamais le commiter ni l'envoyer.

## 5. Lancer

```bash
docker compose -f docker-compose.prod.yml up -d --build
```
La première construction prend 5 à 10 minutes. Vérifier que tout tourne :
```bash
docker compose -f docker-compose.prod.yml ps
```
Tous les services doivent être `running` (et `healthy` pour `db` et `api`).

## 6. Créer le compte administrateur

**Ne jamais lancer `seed_demo` en production** (il efface la base ; il est d'ailleurs bloqué).
```bash
docker compose -f docker-compose.prod.yml exec api python -m scripts.create_admin votre.email@exemple.com
```
Le mot de passe est demandé deux fois (10 caractères minimum, au moins une lettre et un chiffre).
À la connexion, un code à usage unique est envoyé par e-mail à cette adresse.

Ouvrir ensuite **https://VOTRE-DOMAINE** (affiché à la fin de l'étape 4).

## 7. Faire tester par des professionnels

1. Le professionnel s'inscrit via **« Je suis soignant »** (ou `https://VOTRE-DOMAINE/inscription?role=pro`),
   confirme son e-mail avec le code reçu et dépose son justificatif (carte de l'Ordre, PDF/JPG/PNG).
2. L'administrateur le valide dans **Administration → Comptes**. Il peut alors prescrire, suivre des patients
   et recevoir les alertes.
3. Les patients s'inscrivent depuis la page d'accueil, puis invitent leur soignant (ou l'inverse).

Points à connaître pendant le pilote :
- **Les SMS ne sont pas encore branchés** : les codes partent par e-mail. Les testeurs doivent donc
  s'inscrire avec une adresse e-mail. La saisie de mesures par SMS sera active une fois une passerelle
  (Orange SMS API, etc.) reliée à `send_sms` dans `backend/app/services/notifications.py`.
- Les seuils d'alerte sont des valeurs de départ : les faire relire et valider par un médecin dans
  **Administration → Règles** (la validation est tracée).
- Le modèle IA est entraîné sur des données synthétiques : le présenter comme une démonstration.

### Données de santé : précaution indispensable
Tant que les formalités ne sont pas faites, **utiliser des patients fictifs ou des volontaires informés**
(consentement écrit, finalité de test expliquée). Avant tout usage avec de vrais patients :
déclaration / autorisation auprès de la **CDP** (Commission de protection des données personnelles,
loi n° 2008-12), choix d'un hébergement adapté aux données de santé (et encadrement du transfert si le
serveur est hors du Sénégal), politique de confidentialité et conditions d'utilisation affichées.
Faire valider ces points par un juriste.

## 8. Mettre à jour l'application

```bash
cd ~/diabcare-221
git pull
docker compose -f docker-compose.prod.yml up -d --build
```
Les migrations de la base s'appliquent automatiquement au démarrage de l'API ; les données sont conservées.

## 9. Sauvegardes

Une sauvegarde est faite chaque jour dans `~/diabcare-221/backups/` (14 dernières conservées).
**Copier régulièrement ces fichiers hors du serveur**, par exemple depuis votre ordinateur :
```bash
scp root@IP_DU_SERVEUR:~/diabcare-221/backups/*.dump .
```

Restaurer une sauvegarde (remplace les données actuelles) :
```bash
docker compose -f docker-compose.prod.yml exec -T db pg_restore -U diabcare -d diabcare --clean --if-exists < backups/diabcare-AAAA-MM-JJ.dump
```

Les justificatifs déposés sont dans le volume Docker `uploads` ; pour les sauvegarder :
```bash
docker run --rm -v diabcare-221_uploads:/u -v "$PWD/backups":/b alpine tar czf /b/uploads-$(date +%F).tgz -C /u .
```

## 10. Passer à un vrai nom de domaine

1. Chez le registraire, créer un enregistrement **A** `diabcare221.sn` (ou `app.…`) vers l'IP du serveur.
2. Dans `.env`, remplacer `DOMAIN=…sslip.io` par le domaine.
3. `docker compose -f docker-compose.prod.yml up -d` — Caddy obtient le nouveau certificat tout seul.
4. Dans Brevo, authentifier le domaine (SPF / DKIM) pour que les e-mails n'arrivent pas en spam.

## 11. Dépannage

| Symptôme | Commande / solution |
|---|---|
| Voir les erreurs de l'API | `docker compose -f docker-compose.prod.yml logs -f api` |
| Les codes n'arrivent pas | `logs api \| grep EMAIL` : « échec » = identifiants Brevo ou expéditeur non vérifié ; vérifier aussi les spams |
| Pas de certificat HTTPS | `logs caddy` ; les ports 80 et 443 doivent être ouverts chez l'hébergeur et dans `ufw` |
| L'API refuse de démarrer | un secret de `.env` est vide ou trop court (message explicite dans `logs api`) |
| Redémarrer un service | `docker compose -f docker-compose.prod.yml restart api` |
| Compte admin verrouillé ou mot de passe perdu | relancer `scripts.create_admin` avec la même adresse |
