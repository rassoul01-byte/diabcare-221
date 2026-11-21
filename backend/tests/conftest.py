from __future__ import annotations

import os

os.environ.setdefault("DIABCARE_ENV", "test")
os.environ.setdefault("DIABCARE_DATABASE_URL", "postgresql+psycopg://postgres@127.0.0.1:5433/diabcare_test")
os.environ.setdefault("DIABCARE_SCHEDULER_ENABLED", "false")
os.environ.setdefault("DIABCARE_RATE_LIMIT_PER_MINUTE", "100000")
os.environ.setdefault("DIABCARE_AUTH_RATE_LIMIT_PER_MINUTE", "100000")
# parcours d inscription historique ; la validation par l admin est testée dans test_validation_comptes.py
os.environ.setdefault("DIABCARE_VALIDATION_COMPTES", "false")

import pytest  # noqa: E402

from app.db.migrate import migrate  # noqa: E402


@pytest.fixture(scope="session")
def db_url() -> str:
    url = os.environ["DIABCARE_DATABASE_URL"]
    migrate(url, reset=True)
    return url


@pytest.fixture(scope="session")
def client(db_url):
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app) as c:
        yield c
