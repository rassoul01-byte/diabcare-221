from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, IntegrityError

log = logging.getLogger("diabcare")


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict | None = None):
        self.status, self.code, self.message, self.details = status, code, message, details or {}


def NotFound(what: str = "Ressource") -> AppError:  # noqa: N802
    return AppError(404, "NOT_FOUND", f"{what} introuvable")


def Forbidden(message: str = "Accès refusé") -> AppError:  # noqa: N802
    return AppError(403, "FORBIDDEN", message)


def Invalid(message: str, field: str | None = None) -> AppError:  # noqa: N802
    return AppError(422, "INVALID", message, {"field": field} if field else None)


def Conflict(message: str) -> AppError:  # noqa: N802
    return AppError(409, "CONFLICT", message)


def _body(code: str, message: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def install(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app(_: Request, e: AppError):
        return JSONResponse(_body(e.code, e.message, e.details), status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def _val(_: Request, e: RequestValidationError):
        errs = [{"field": ".".join(str(x) for x in err["loc"][1:]), "message": err["msg"]} for err in e.errors()]
        msg = errs[0]["message"].removeprefix("Value error, ") if errs else "Données invalides"
        return JSONResponse(_body("INVALID", msg, {"errors": errs}), status_code=422)

    @app.exception_handler(IntegrityError)
    async def _integrity(_: Request, e: IntegrityError):
        sqlstate = getattr(e.orig, "sqlstate", "")
        if sqlstate == "23505":
            return JSONResponse(_body("CONFLICT", "Cet élément existe déjà"), status_code=409)
        if sqlstate == "23514":
            return JSONResponse(_body("INVALID", "Valeur hors des limites autorisées"), status_code=422)
        log.exception("integrity error")
        return JSONResponse(_body("INVALID", "Données incohérentes"), status_code=422)

    @app.exception_handler(DBAPIError)
    async def _db(_: Request, e: DBAPIError):
        sqlstate = getattr(e.orig, "sqlstate", "")
        if sqlstate == "P0001":  # trigger métier (prescripteur)
            return JSONResponse(_body("FORBIDDEN", str(e.orig).split("\n")[0]), status_code=403)
        if sqlstate == "P0002":  # chevauchement RDV
            return JSONResponse(_body("CONFLICT", str(e.orig).split("\n")[0]), status_code=409)
        log.exception("db error")
        return JSONResponse(_body("SERVER_ERROR", "Erreur interne"), status_code=500)
