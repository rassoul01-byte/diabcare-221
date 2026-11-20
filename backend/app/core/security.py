from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import settings

_ph = PasswordHasher()  # Argon2id, paramètres OWASP par défaut


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


# Hash factice pour égaliser le temps de réponse quand le compte n'existe pas (anti-énumération)
DUMMY_HASH = _ph.hash("dummy-password-for-timing")


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str, salt: str) -> str:
    return hmac.new(settings.jwt_secret.encode(), f"{salt}:{code}".encode(), hashlib.sha256).hexdigest()


def otp_matches(code: str, salt: str, hashed: str) -> bool:
    return hmac.compare_digest(hash_otp(code, salt), hashed)


def now() -> datetime:
    return datetime.now(UTC)


def create_access_token(user_id: str, role: str) -> str:
    payload = {"sub": str(user_id), "role": role, "type": "access", "iat": now(),
               "exp": now() + timedelta(minutes=settings.access_token_minutes), "jti": secrets.token_hex(8)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    data = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if data.get("type") != "access":
        raise jwt.InvalidTokenError("type de jeton invalide")
    return data


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)
