"""Exécute les migrations SQL de backend/db/migrations dans l'ordre (idempotent)."""
from __future__ import annotations

import sys
from pathlib import Path

import psycopg

MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "migrations"


def to_psycopg_url(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://")


def migrate(url: str, reset: bool = False) -> list[str]:
    applied: list[str] = []
    with psycopg.connect(to_psycopg_url(url), autocommit=True) as conn:
        if reset:
            conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migration (nom TEXT PRIMARY KEY, appliquee_le TIMESTAMPTZ NOT NULL DEFAULT now())")
        done = {r[0] for r in conn.execute("SELECT nom FROM schema_migration").fetchall()}
        for f in sorted(MIGRATIONS.glob("*.sql")):
            if f.name in done:
                continue
            with conn.transaction():
                conn.execute(f.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migration (nom) VALUES (%s)", (f.name,))
            applied.append(f.name)
    return applied


if __name__ == "__main__":
    from app.core.config import settings

    print(migrate(settings.database_url, reset="--reset" in sys.argv) or "à jour")
