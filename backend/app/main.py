import asyncio
import hmac
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from . import account, auth, custom_foods, errors, foods, meals, profile, ratelimit, recognize, trends
from .config import get_settings
from .db import close_client, ensure_indexes, get_db

# Logs carry event names and ids only - no request bodies, passwords, tokens or image data.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

DB_RETRY_FIRST_S = 2.0
DB_RETRY_MAX_S = 60.0
db_state = {"ready": False, "error": None}


async def prepare_db_once() -> None:
    await ensure_indexes()
    await foods.seed_foods()


async def prepare_db(first_try_failed: bool) -> None:
    """Create indexes and seed foods. If MongoDB is down at startup the app still boots (search and
    logging return 503 meanwhile) and this keeps retrying with a growing delay."""
    delay = DB_RETRY_FIRST_S
    if first_try_failed:
        await asyncio.sleep(delay)
    while True:
        try:
            await prepare_db_once()
            db_state.update(ready=True, error=None)
            log.info("database ready")
            return
        except Exception as e:  # noqa: BLE001 - any driver error means "not yet"
            db_state.update(ready=False, error=type(e).__name__)
            log.warning("database not ready (%s); retrying in %.0f s", type(e).__name__, delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, DB_RETRY_MAX_S)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    try:
        await prepare_db_once()
        db_state.update(ready=True, error=None)
    except Exception as e:  # noqa: BLE001
        db_state.update(ready=False, error=type(e).__name__)
        log.warning("database unreachable at startup (%s); retrying in the background", type(e).__name__)
        task = asyncio.create_task(prepare_db(first_try_failed=True))
    await run_in_threadpool(recognize.load_model)  # CLIP loads once, at startup
    yield
    if task:
        task.cancel()
    await close_client()


settings = get_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
errors.install(app)
for r in (auth.router, account.router, foods.router, custom_foods.router, recognize.router, meals.router, profile.router, trends.router):
    app.include_router(r)


def is_admin(request: Request) -> bool:
    s = get_settings()
    sent = request.headers.get("x-admin-token", "")
    return bool(s.admin_token) and bool(sent) and hmac.compare_digest(sent, s.admin_token)


@app.get("/api/health")
async def health(request: Request):
    """Public: {"status": "ok" | "degraded"} only. Details in development or with X-Admin-Token."""
    try:
        await get_db().command("ping")
        db = "connected"
    except Exception:
        db = "unreachable"
    m = recognize.model_state()
    status = "ok" if db == "connected" and db_state["ready"] and m["loaded"] else "degraded"
    s = get_settings()
    if s.env != "development" and not is_admin(request):
        return {"status": status}
    return {"status": status, "db": db, "db_ready": db_state["ready"], "model_loaded": m["loaded"],
            "model_error": m["error"], "jwt_secret_ephemeral": s.jwt_secret_ephemeral,
            # lets you check PROXY_HOPS after a deploy: client_ip should be your own address
            "client_ip": ratelimit.client_ip(request),
            "forwarded_for_entries": len([p for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]),
            "via_vercel": bool(s.proxy_secret) and hmac.compare_digest(request.headers.get("x-proxy-secret", ""),
                                                                       s.proxy_secret)}
