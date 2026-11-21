"""Accès base : SQLAlchemy Core + SQL paramétré (aucune concaténation de valeurs → pas d'injection SQL)."""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from sqlalchemy import Connection, create_engine, text

from app.core.config import settings

# pool_recycle : les bases serverless (Neon) ferment les connexions inactives
engine = create_engine(settings.database_url, pool_pre_ping=True, pool_recycle=280, pool_size=5, max_overflow=10, future=True)


def get_db() -> Iterator[Connection]:
    """Une transaction par requête HTTP : commit si succès, rollback sinon.
    Un endpoint peut appeler conn.commit() pour conserver une trace avant de lever une erreur
    (ex. compteur d'échecs de connexion)."""
    with engine.connect() as conn:
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


def all_(conn: Connection, sql: str, **params: Any) -> list[dict]:
    return [dict(r) for r in conn.execute(text(sql), params).mappings().all()]


def one(conn: Connection, sql: str, **params: Any) -> dict | None:
    r = conn.execute(text(sql), params).mappings().first()
    return dict(r) if r else None


def scalar(conn: Connection, sql: str, **params: Any) -> Any:
    return conn.execute(text(sql), params).scalar()


def run(conn: Connection, sql: str, **params: Any) -> int:
    return conn.execute(text(sql), params).rowcount
