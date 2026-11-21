#!/usr/bin/env bash
# Crée le fichier .env de production avec des secrets aléatoires. À lancer une seule fois sur le serveur.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .env ]; then echo ".env existe déjà : rien n'est modifié."; exit 0; fi
rnd() { openssl rand -hex "$1"; }
IP=$(curl -fsS https://api.ipify.org || hostname -I | awk '{print $1}')
DOMAIN_DEFAUT="$(echo "$IP" | tr . -).sslip.io"
read -rp "Nom de domaine [${DOMAIN_DEFAUT}] : " DOMAIN
DOMAIN=${DOMAIN:-$DOMAIN_DEFAUT}
read -rp "Identifiant SMTP Brevo (laisser vide pour plus tard) : " SMTP_USER
read -rsp "Clé SMTP Brevo (laisser vide pour plus tard) : " SMTP_PASSWORD; echo
read -rp "Adresse d'expédition vérifiée dans Brevo : " SMTP_MAIL
sed -e "s|^DOMAIN=.*|DOMAIN=${DOMAIN}|" \
    -e "s|^DB_PASSWORD=.*|DB_PASSWORD=$(rnd 24)|" \
    -e "s|^JWT_SECRET=.*|JWT_SECRET=$(rnd 48)|" \
    -e "s|^SMS_GATEWAY_SECRET=.*|SMS_GATEWAY_SECRET=$(rnd 24)|" \
    -e "s|^SMTP_USER=.*|SMTP_USER=${SMTP_USER}|" \
    -e "s|^SMTP_PASSWORD=.*|SMTP_PASSWORD=${SMTP_PASSWORD}|" \
    -e "s|^SMTP_FROM=.*|SMTP_FROM=DiabCare 221 <${SMTP_MAIL:-no-reply@${DOMAIN}}>|" \
    .env.production.example > .env
chmod 600 .env
echo ".env créé. Application : https://${DOMAIN}"
