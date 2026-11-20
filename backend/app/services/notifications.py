"""Notifications multi-canaux (NOT-01 à NOT-06).

Les envois SMS / e-mail passent par des « fournisseurs » interchangeables. En dev/test, ils écrivent
dans OUTBOX (consultable par les tests et par /api/v1/dev/outbox) au lieu d'appeler une passerelle réelle.
"""
from __future__ import annotations

import logging
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Connection

from app.core.security import now
from app.db.session import all_, one, run

log = logging.getLogger("diabcare.notifications")
TZ = ZoneInfo("Africa/Dakar")
OUTBOX: list[dict] = []


# ---------------------------------------------------------------- fournisseurs
def send_sms(numero: str, texte: str) -> None:
    OUTBOX.append({"canal": "SMS", "to": numero, "texte": texte[:480], "le": now().isoformat()})
    log.info("SMS -> %s : %s", numero, texte[:160])


def send_email(adresse: str, sujet: str, corps: str) -> None:
    OUTBOX.append({"canal": "EMAIL", "to": adresse, "sujet": sujet, "texte": corps, "le": now().isoformat()})
    log.info("EMAIL -> %s : %s", adresse, sujet)


# ---------------------------------------------------------------- préférences
DEFAULT_PREFS = {"canal_in_app": True, "canal_sms": True, "canal_email": True, "canal_push": False,
                 "silence_debut": None, "silence_fin": None}


def preferences(conn: Connection, user_id) -> dict:
    p = one(conn, "SELECT * FROM preference_notification WHERE id_utilisateur=:u", u=user_id)
    return p or {**DEFAULT_PREFS, "id_utilisateur": user_id}


def _in_silence(t: time, debut: time | None, fin: time | None) -> bool:
    if not debut or not fin or debut == fin:
        return False
    return debut <= t < fin if debut < fin else (t >= debut or t < fin)


def fin_silence(moment: datetime, prefs: dict) -> datetime:
    """Renvoie l'instant d'envoi en tenant compte des heures silencieuses (NOT-05)."""
    local = moment.astimezone(TZ)
    debut, fin = prefs.get("silence_debut"), prefs.get("silence_fin")
    if not _in_silence(local.time(), debut, fin):
        return moment
    cible = local.replace(hour=fin.hour, minute=fin.minute, second=0, microsecond=0)
    if cible <= local:
        cible += timedelta(days=1)
    return cible.astimezone(moment.tzinfo)


# ---------------------------------------------------------------- création
def notify(conn: Connection, user_id, type_: str, titre: str, contenu: str = "", *, gravite: str | None = None,
           alerte_id=None, lien: str | None = None, quand: datetime | None = None, sms: bool | None = None,
           cle: str | None = None) -> None:
    """Crée les notifications selon les préférences.
    - IN_APP : toujours créée (c'est l'historique consultable, NOT-06).
    - SMS : alertes ELEVEE/CRITIQUE (NOT-04) ou rappels si l'utilisateur l'accepte.
    - Les alertes CRITIQUES ignorent les heures silencieuses et la désactivation des canaux.
    """
    prefs = preferences(conn, user_id)
    u = one(conn, "SELECT email, telephone, telephone_verifie FROM utilisateur WHERE id_utilisateur=:u", u=user_id)
    if not u:
        return
    critique = gravite == "CRITIQUE"
    moment = quand or now()
    envoi = moment if critique else fin_silence(moment, prefs)
    rows = [("IN_APP", moment)]
    want_sms = sms if sms is not None else gravite in ("ELEVEE", "CRITIQUE")
    if want_sms and u["telephone"] and (prefs["canal_sms"] or critique):
        rows.append(("SMS", envoi))
    if gravite in ("ELEVEE", "CRITIQUE") and u["email"] and (prefs["canal_email"] or critique):
        rows.append(("EMAIL", envoi))
    for canal, quand_ in rows:
        run(conn, """INSERT INTO notification (id_utilisateur, id_alerte, canal, type, titre, contenu, lien, programmee_le, envoyee_le, cle)
                     VALUES (:u, :a, :c, :t, :ti, :co, :l, :p, :e, :k) ON CONFLICT DO NOTHING""",
            u=user_id, a=alerte_id, c=canal, t=type_, ti=titre[:200], co=contenu, l=lien, p=quand_,
            e=quand_ if canal == "IN_APP" and quand_ <= now() else None, k=cle)


def dispatch_pending(conn: Connection, limit: int = 200) -> int:
    """Envoie les notifications SMS/e-mail échues (tâche planifiée)."""
    due = all_(conn, """SELECT n.id_notification, n.canal, n.titre, n.contenu, u.email, u.telephone
                        FROM notification n JOIN utilisateur u USING (id_utilisateur)
                        WHERE n.envoyee_le IS NULL AND n.erreur IS NULL AND n.programmee_le <= now()
                        ORDER BY n.programmee_le LIMIT :lim FOR UPDATE OF n SKIP LOCKED""", lim=limit)
    for n in due:
        try:
            if n["canal"] == "SMS" and n["telephone"]:
                send_sms(n["telephone"], f"DiabCare: {n['titre']}. {n['contenu'] or ''}")
            elif n["canal"] == "EMAIL" and n["email"]:
                send_email(n["email"], f"DiabCare 221 — {n['titre']}", n["contenu"] or "")
            run(conn, "UPDATE notification SET envoyee_le = now() WHERE id_notification=:i", i=n["id_notification"])
        except Exception as e:  # noqa: BLE001 — on trace l'échec, la tâche continue
            run(conn, "UPDATE notification SET erreur=:e WHERE id_notification=:i", e=str(e)[:500], i=n["id_notification"])
    return len(due)
