"""Notifications multi-canaux (NOT-01 à NOT-06).

Les envois SMS / e-mail passent par des « fournisseurs » interchangeables. En dev/test, ils écrivent
dans OUTBOX (consultable par les tests et par /api/v1/dev/outbox) au lieu d'appeler une passerelle réelle.
"""
from __future__ import annotations

import html
import logging
import smtplib
import threading
from datetime import datetime, time, timedelta
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from sqlalchemy import Connection

from app.core.config import settings
from app.core.security import now
from app.db.session import all_, one, run

log = logging.getLogger("diabcare.notifications")
TZ = ZoneInfo("Africa/Dakar")
OUTBOX: list[dict] = []
OUTBOX_MAX = 500  # borne mémoire (OUTBOX ne sert qu'au dev et aux tests)


def _outbox(entree: dict) -> None:
    OUTBOX.append(entree)
    del OUTBOX[:-OUTBOX_MAX]


# ---------------------------------------------------------------- fournisseurs
def send_sms(numero: str, texte: str) -> None:
    _outbox({"canal": "SMS", "to": numero, "texte": texte[:480], "le": now().isoformat()})
    log.info("SMS -> %s : %s", numero, texte[:160])


def _email_html(sujet: str, corps: str) -> str:
    texte = html.escape(corps).replace("\n", "<br>")
    lien = f'<p style="margin:24px 0 0"><a href="{settings.public_url}" style="color:#04785f;font-weight:600">{settings.public_url}</a></p>' if settings.public_url else ""
    return f"""<!doctype html><html><body style="margin:0;background:#f4f7f6;font-family:Arial,sans-serif;color:#1e2330">
<table width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 16px">
<table width="100%" style="max-width:520px;background:#fff;border-radius:16px;overflow:hidden" cellpadding="0" cellspacing="0">
<tr><td style="background:#04785f;padding:20px 28px;color:#fff;font-size:20px;font-weight:700">DiabCare <span style="color:#ffc070">221</span></td></tr>
<tr><td style="padding:28px"><h1 style="font-size:18px;margin:0 0 12px">{html.escape(sujet)}</h1>
<p style="font-size:15px;line-height:1.6;margin:0">{texte}</p>{lien}</td></tr>
<tr><td style="padding:16px 28px;background:#f6f7f9;font-size:12px;color:#667591">Aide au suivi — ne remplace pas une consultation médicale. Ne partagez jamais vos codes.</td></tr>
</table></td></tr></table></body></html>"""


def _smtp_send(adresse: str, sujet: str, corps: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = sujet
    msg["From"] = settings.smtp_from
    msg["To"] = adresse
    msg.set_content(corps)
    msg.add_alternative(_email_html(sujet, corps), subtype="html")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
            s.ehlo()
            if s.has_extn("starttls"):
                s.starttls()
                s.ehlo()
            elif settings.smtp_host not in ("localhost", "127.0.0.1"):
                # jamais d'identifiants ni de codes en clair sur Internet
                raise RuntimeError(f"Le serveur SMTP {settings.smtp_host} ne propose pas STARTTLS")
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
        log.info("EMAIL envoyé -> %s : %s", adresse, sujet)
    except Exception:  # un échec d'envoi ne doit jamais faire échouer la requête
        log.exception("EMAIL échec -> %s : %s", adresse, sujet)


def send_email(adresse: str, sujet: str, corps: str) -> None:
    _outbox({"canal": "EMAIL", "to": adresse, "sujet": sujet, "texte": corps, "le": now().isoformat()})
    if settings.smtp_host and settings.env != "test":
        # envoi hors du fil de la requête : la réponse n'attend pas le serveur SMTP
        threading.Thread(target=_smtp_send, args=(adresse, sujet, corps), daemon=True).start()
    else:
        log.info("EMAIL (simulé) -> %s : %s", adresse, sujet)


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
