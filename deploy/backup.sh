#!/bin/sh
# Sauvegarde quotidienne de la base (format pg_dump personnalisé), conservée 14 jours.
# Restauration : voir docs/DEPLOIEMENT.md, section « Sauvegardes ».
while true; do
  f="/backups/diabcare-$(date +%F).dump"
  if pg_dump -h db -U diabcare -Fc diabcare > "$f.tmp"; then
    mv "$f.tmp" "$f"
    echo "sauvegarde ok : $f"
  else
    echo "ÉCHEC de la sauvegarde $(date)"
  fi
  # ne garde que les 14 sauvegardes les plus récentes
  ls -1t /backups/diabcare-*.dump 2>/dev/null | tail -n +15 | while read -r vieux; do rm -f "$vieux"; done
  sleep 86400
done
