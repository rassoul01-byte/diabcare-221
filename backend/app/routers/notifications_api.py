"""NOT-06 : consultation et marquage lu / non lu."""
from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.config import settings
from app.core.deps import DB, User
from app.core.errors import NotFound
from app.db.session import all_, one, run, scalar
from app.services.notifications import OUTBOX

router = APIRouter(tags=["Notifications"])


class LueIn(BaseModel):
    lue: bool = True


@router.get("/notifications", summary="NOT-06 Mes notifications")
def lister(db: DB, user: User, non_lues: bool = False, page: int = Query(1, ge=1), taille: int = Query(30, ge=1, le=100)):
    w = "id_utilisateur=:u AND canal='IN_APP' AND programmee_le <= now()" + (" AND NOT lue" if non_lues else "")
    items = all_(db, f"""SELECT n.*, a.gravite FROM notification n LEFT JOIN alerte a USING (id_alerte)
                         WHERE {w.replace('id_utilisateur', 'n.id_utilisateur')} ORDER BY programmee_le DESC LIMIT :l OFFSET :o""",
                 u=user.id, l=taille, o=(page - 1) * taille)
    return {"items": items, "non_lues": scalar(db, "SELECT count(*) FROM notification WHERE id_utilisateur=:u AND canal='IN_APP' AND NOT lue AND programmee_le <= now()", u=user.id)}


@router.patch("/notifications/{notif_id}", summary="Marquer lu / non lu")
def marquer(notif_id: str, body: LueIn, db: DB, user: User):
    if not run(db, "UPDATE notification SET lue=:l WHERE id_notification=:i AND id_utilisateur=:u", l=body.lue, i=notif_id, u=user.id):
        raise NotFound("Notification")
    return one(db, "SELECT * FROM notification WHERE id_notification=:i", i=notif_id)


@router.post("/notifications/tout-lire", summary="Tout marquer comme lu")
def tout_lire(db: DB, user: User):
    return {"marquees": run(db, "UPDATE notification SET lue=true WHERE id_utilisateur=:u AND canal='IN_APP' AND NOT lue", u=user.id)}


if settings.env != "prod":
    @router.get("/dev/outbox", tags=["Développement"], summary="SMS / e-mails simulés (hors production)")
    def outbox(limit: int = 30):
        return list(reversed(OUTBOX[-limit:]))
