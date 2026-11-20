"""ACC-01 (synchronisation hors-ligne idempotente) et ACC-02 (saisie par SMS)."""
import hmac
import re
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header
from pydantic import BaseModel, Field, ValidationError

from app.core.audit import audit
from app.core.config import settings
from app.core.deps import DB, Patient
from app.core.errors import AppError
from app.core.security import now
from app.db.session import one
from app.services.mesures import TYPES, GlycemieIn, PoidsIn, TensionIn, enregistrer
from app.services.notifications import send_sms

router = APIRouter(tags=["Hors-ligne et SMS"])
SYNC_TYPES = ("glycemies", "tensions", "poids", "insuline", "repas", "activites")


class SyncItem(BaseModel):
    type: Literal["glycemies", "tensions", "poids", "insuline", "repas", "activites"]
    id_client: UUID
    data: dict[str, Any]


class SyncIn(BaseModel):
    mesures: list[SyncItem] = Field(max_length=500)


@router.post("/sync/mesures", summary="ACC-01 Synchroniser les saisies hors-ligne")
def synchroniser(body: SyncIn, db: DB, user: Patient):
    """Chaque élément est traité dans un point de sauvegarde : une erreur n'annule pas les autres.
    Un id_client déjà connu renvoie DOUBLON (jamais d'écrasement silencieux, RG-22)."""
    res = []
    for it in body.mesures:
        t = TYPES[it.type]
        try:
            m = t.model(**{**it.data, "id_client": it.id_client})
        except ValidationError as e:
            res.append({"id_client": str(it.id_client), "statut": "ERREUR", "message": e.errors()[0]["msg"].removeprefix("Value error, ")})
            continue
        sp = db.begin_nested()
        try:
            row, created, alerts = enregistrer(db, t, user.id, m, auteur_id=user.id, source="SYNC_HORS_LIGNE", ip=user.ip)
            sp.commit()
            res.append({"id_client": str(it.id_client), "statut": "CREE" if created else "DOUBLON", "id": str(row[t.pk]),
                        "alertes": [{"gravite": a["gravite"], "message": a["message"]} for a in alerts]})
        except Exception as e:  # noqa: BLE001
            sp.rollback()
            msg = getattr(e, "message", None) or "Mesure refusée"
            res.append({"id_client": str(it.id_client), "statut": "ERREUR", "message": msg})
    audit(db, "SYNCHRONISATION", user_id=user.id, patient=user.id,
          details={"total": len(res), "crees": sum(r["statut"] == "CREE" for r in res)}, ip=user.ip)
    return {"resultats": res}


# ---------------------------------------------------------------- SMS
CTX = {"JEUN": "A_JEUN", "AJEUN": "A_JEUN", "AVANT": "AVANT_REPAS", "AV": "AVANT_REPAS", "APRES": "APRES_REPAS", "AP": "APRES_REPAS",
       "COUCHER": "COUCHER", "NUIT": "NUIT"}
AIDE = "Format : GLY 1,05 JEUN (ou AVANT, APRES, COUCHER, NUIT) | TA 130/80 | POIDS 72,5"


class SmsIn(BaseModel):
    expediteur: str = Field(alias="from")
    texte: str = Field(alias="text", max_length=480)


def parse_sms(texte: str) -> tuple[str, dict] | None:
    t = texte.strip().upper().replace("À", "A").replace("É", "E").replace("È", "E")
    if m := re.fullmatch(r"(?:GLY|G)\s+(\d+(?:[.,]\d+)?)\s*(MMOL)?\s*([A-Z]+)?", t):
        v = float(m.group(1).replace(",", "."))
        # g/L par défaut ; une valeur > 6 est forcément en mmol/L (≤ 33,3) ou en mg/dL
        unite = "mmol/L" if (m.group(2) or 6 < v <= 33.3) else "mg/dL" if v > 33.3 else "g/L"
        return "glycemies", {"valeur": v, "unite": unite, "contexte": CTX.get(m.group(3) or "", "AUTRE")}
    if m := re.fullmatch(r"(?:TA|TENSION)\s+(\d{2,3})\s*/\s*(\d{2,3})(?:\s+(\d{2,3}))?", t):
        return "tensions", {"systolique": int(m.group(1)), "diastolique": int(m.group(2)),
                            "frequence_cardiaque": int(m.group(3)) if m.group(3) else None}
    if m := re.fullmatch(r"(?:POIDS|P)\s+(\d+(?:[.,]\d+)?)", t):
        return "poids", {"poids_kg": float(m.group(1).replace(",", "."))}
    return None


@router.post("/sms/inbound", summary="ACC-02 Réception d'une mesure par SMS (passerelle)")
def sms_inbound(body: SmsIn, db: DB, x_sms_secret: str = Header(default="")):
    if not hmac.compare_digest(x_sms_secret, settings.sms_gateway_secret):
        raise AppError(401, "UNAUTHENTICATED", "Passerelle non authentifiée")
    from app.routers.auth import normalize_phone
    try:
        tel = normalize_phone(body.expediteur)
    except ValueError:
        return {"reponse": "Numéro invalide"}
    u = one(db, """SELECT u.id_utilisateur FROM utilisateur u JOIN patient p ON p.id_patient=u.id_utilisateur
                   WHERE u.telephone=:t AND u.telephone_verifie AND u.statut='ACTIF'""", t=tel)
    if not u:
        rep = "DiabCare: numéro non reconnu ou non vérifié. Activez la saisie SMS depuis l'application."
        send_sms(tel, rep)
        return {"reponse": rep}
    parsed = parse_sms(body.texte)
    if not parsed:
        rep = f"DiabCare: message non compris. {AIDE}"
        send_sms(tel, rep)
        return {"reponse": rep}
    key, data = parsed
    t = TYPES[key]
    data["mesure_le"] = now()
    try:
        m = {"glycemies": GlycemieIn, "tensions": TensionIn, "poids": PoidsIn}[key](**data)
    except ValidationError as e:
        rep = f"DiabCare: valeur refusée ({e.errors()[0]['msg'].removeprefix('Value error, ')})."
        send_sms(tel, rep)
        return {"reponse": rep}
    # anti-doublon : même valeur reçue dans les 2 dernières minutes (renvoi par l'opérateur)
    if key == "glycemies" and one(db, """SELECT 1 AS x FROM mesure_glycemie WHERE id_patient=:p AND source='SMS' AND valeur_g_l=:v
                                         AND created_at > now() - interval '2 minutes'""", p=u["id_utilisateur"], v=m.valeur_g_l):
        return {"reponse": "doublon ignoré"}
    row, _, alerts = enregistrer(db, t, u["id_utilisateur"], m, auteur_id=u["id_utilisateur"], source="SMS")
    if key == "glycemies":
        rep = f"DiabCare: glycémie {str(m.valeur_g_l).replace('.', ',')} g/L enregistrée."
    elif key == "tensions":
        rep = f"DiabCare: tension {m.systolique}/{m.diastolique} enregistrée."
    else:
        rep = f"DiabCare: poids {str(m.poids_kg).replace('.', ',')} kg enregistré."
    if alerts:
        rep += " ATTENTION: " + alerts[0]["message"]
    send_sms(tel, rep[:320])
    return {"reponse": rep, "id": str(row[t.pk])}

