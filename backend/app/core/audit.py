"""Journal d'audit en ajout seul (RG-18, TRA-01)."""
from __future__ import annotations

import ipaddress
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text


def _default(o: Any):
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    if isinstance(o, (Decimal, UUID)):
        return str(o)
    return str(o)


def safe_ip(ip: str | None) -> str | None:
    try:
        return str(ipaddress.ip_address(ip)) if ip else None
    except ValueError:
        return None


def audit(conn: Connection, action: str, *, user_id: Any = None, entite: str | None = None, id_entite: Any = None,
          patient: Any = None, details: dict | None = None, ip: str | None = None) -> None:
    conn.execute(
        text("""INSERT INTO journal_audit (id_utilisateur, action, entite, id_entite, id_patient_concerne, details, adresse_ip)
                VALUES (:u, :a, :e, :ie, :p, CAST(:d AS JSONB), CAST(:ip AS INET))"""),
        {"u": user_id, "a": action, "e": entite, "ie": id_entite, "p": patient,
         "d": json.dumps(details or {}, default=_default, ensure_ascii=False), "ip": safe_ip(ip)},
    )
