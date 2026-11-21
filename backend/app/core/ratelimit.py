"""Limitation de débit en mémoire (fenêtre glissante d'une minute, par IP).
En production multi-instances, remplacer par un compteur Redis ou la limitation du reverse-proxy."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.hits: dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        # IP réelle transmise par le proxy (Caddy -> Next -> API ; l API n est pas exposée directement)
        fwd = request.headers.get("x-forwarded-for")
        ip = fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")
        is_auth = request.url.path.startswith("/api/v1/auth/")
        limit = settings.auth_rate_limit_per_minute if is_auth else settings.rate_limit_per_minute
        key = f"{ip}:{'auth' if is_auth else 'api'}"
        q, t = self.hits[key], time.monotonic()
        while q and t - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return JSONResponse({"error": {"code": "RATE_LIMITED", "message": "Trop de requêtes, réessayez dans une minute", "details": {}}},
                                status_code=429, headers={"Retry-After": "60"})
        q.append(t)
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Cache-Control", "no-store")  # données de santé : jamais en cache partagé
        if settings.env == "prod":
            resp.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
        return resp
