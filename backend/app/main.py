from __future__ import annotations

import importlib
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core import errors
from app.core.config import settings
from app.core.ratelimit import RateLimitMiddleware, SecurityHeadersMiddleware

logging.basicConfig(level=logging.INFO, format='{"t":"%(asctime)s","lvl":"%(levelname)s","log":"%(name)s","msg":"%(message)s"}')

ROUTERS = ["auth", "profils", "mesures", "suivis", "alertes", "notifications_api", "traitements", "rendez_vous",
           "predictions", "sync_sms", "dossier", "admin_plus", "admin", "pro", "compte"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.bootstrap_admin_email:
        from app.services.bootstrap import creer_admin_initial
        creer_admin_initial(settings.bootstrap_admin_email)
    sched = None
    if settings.scheduler_enabled:
        from app.jobs.scheduler import start_scheduler
        sched = start_scheduler()
    yield
    if sched:
        sched.shutdown(wait=False)


app = FastAPI(
    title="DiabCare 221 API",
    version="1.0.0",
    description="Plateforme de suivi des patients diabétiques au Sénégal. "
                "Les prédictions sont une aide au suivi et ne remplacent pas un avis médical.",
    lifespan=lifespan,
    docs_url="/api/docs", openapi_url="/api/openapi.json",
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
errors.install(app)

api = APIRouter(prefix="/api/v1")
for name in ROUTERS:
    try:
        mod = importlib.import_module(f"app.routers.{name}")
    except ModuleNotFoundError as e:
        if e.name == f"app.routers.{name}":
            continue  # module pas encore livré
        raise
    api.include_router(mod.router)
app.include_router(api)


@app.get("/api/health", tags=["Supervision"])
def health():
    from app.db.session import engine
    from sqlalchemy import text
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    return {"status": "ok", "version": app.version}
