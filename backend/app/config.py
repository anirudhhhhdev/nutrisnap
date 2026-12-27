import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
log = logging.getLogger(__name__)

# values that must never sign real tokens
PLACEHOLDER_SECRETS = {"", "change-me", "change-me-in-production", "replace-with-a-long-random-string",
                       "dev-only-secret-change-me-in-production-0123456789", "secret"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "development"            # development | production
    app_name: str = "NutriSnap"
    mongo_uri: str = "mongodb://127.0.0.1:27017"
    mongo_db: str = "nutrisnap"
    jwt_secret: str = ""
    jwt_expire_minutes: int = 60 * 24 * 7
    cors_origins: str = "http://localhost:5176,http://127.0.0.1:5176"

    model_dir: Path = BACKEND_DIR / "models"
    artifacts_dir: Path = BACKEND_DIR / "artifacts"
    foods_file: Path = BACKEND_DIR / "data" / "foods.json"
    max_upload_mb: float = 8.0
    onnx_threads: int = 2
    knn_memory_limit: int = 500
    login_max_failures: int = 5         # per (IP, email) in the window -> 429
    login_window_seconds: int = 300
    login_ip_max_failures: int = 30     # per IP across all emails, 15 minutes
    login_backoff_max_s: int = 30       # per-email growing delay never exceeds this
    register_per_hour: int = 5          # per IP
    recognize_per_hour_user: int = 30
    recognize_per_hour_ip: int = 60
    demo_writes_per_hour: int = 30      # the shared demo account, per visitor (IP)
    demo_writes_per_hour_total: int = 200  # ... and all visitors together
    guest_recognize_per_hour: int = 5   # "try it" on the landing page, per IP
    guest_recognize_per_hour_total: int = 100

    # Client IP (see app/ratelimit.client_ip). Not set: on in production, off in development.
    trust_proxy: bool | None = None
    proxy_hops: int = 1                 # Render appends one entry to X-Forwarded-For
    proxy_secret: str = ""              # sent by the Vercel rewrite as X-Proxy-Secret
    admin_token: str = ""               # X-Admin-Token shows /api/health details in production

    jwt_secret_ephemeral: bool = False

    @model_validator(mode="after")
    def default_trust_proxy(self):
        if self.trust_proxy is None:
            self.trust_proxy = self.env == "production"
        return self

    @model_validator(mode="after")
    def check_secret(self):
        if self.jwt_secret in PLACEHOLDER_SECRETS or len(self.jwt_secret) < 32:
            if self.env != "development":
                raise ValueError("JWT_SECRET is missing, a placeholder or shorter than 32 characters. Generate one with "
                                 "python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
            log.warning("JWT_SECRET not set (or a placeholder): using a random secret for this process only. "
                        "Sessions end when the server restarts. Set JWT_SECRET in backend/.env.")
            self.jwt_secret = secrets.token_urlsafe(48)
            self.jwt_secret_ephemeral = True
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
