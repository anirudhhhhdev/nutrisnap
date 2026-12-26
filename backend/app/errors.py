"""Consistent error JSON: every error response is {"detail": <str | list>, "code": <str>}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from starlette.exceptions import HTTPException  # the base class: also covers unknown URLs and methods

log = logging.getLogger(__name__)

# keep in sync with the API section of docs/API.md
CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed", 409: "conflict",
         413: "payload_too_large", 415: "unsupported_media_type",
         422: "validation_error", 429: "rate_limited", 503: "unavailable"}


def install(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return JSONResponse({"detail": exc.detail, "code": CODES.get(exc.status_code, "error")},
                            status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse({"detail": errors, "code": "validation_error"}, status_code=422)

    @app.exception_handler(PyMongoError)
    async def db_error(_: Request, exc: PyMongoError):
        log.warning("database error: %s", type(exc).__name__)
        return JSONResponse({"detail": "The database is unavailable. Please try again shortly.", "code": "unavailable"},
                            status_code=503)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        log.exception("unhandled error", exc_info=exc)
        return JSONResponse({"detail": "Something went wrong on our side", "code": "server_error"}, status_code=500)
