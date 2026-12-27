import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def database_url(raw: str) -> str:
    """Point PostgreSQL URLs (as given by Neon) at the psycopg 3 driver."""
    for prefix in ("postgres://", "postgresql://"):
        if raw.startswith(prefix):
            return "postgresql+psycopg://" + raw[len(prefix):]
    return raw


def positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip() or str(default)
    if not raw.isdigit() or int(raw) == 0:
        raise RuntimeError(f"{name} must be a positive whole number")
    return int(raw)


def load_config() -> dict:
    production = os.getenv("APP_ENV", "development") == "production"
    url = os.getenv("DATABASE_URL", "").strip()
    origins = os.getenv("CORS_ORIGINS", "" if production else "http://localhost:5173")

    if production and not url:
        raise RuntimeError("DATABASE_URL is required in production")

    return {
        # A relative SQLite path is resolved inside Flask's instance folder.
        "SQLALCHEMY_DATABASE_URI": database_url(url or "sqlite:///edukid.db"),
        # Neon closes idle connections: check them before reuse.
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
        "JWT_SECRET_KEY": os.getenv("JWT_SECRET_KEY", ""),
        "JWT_ACCESS_TOKEN_EXPIRES": timedelta(minutes=positive_int("JWT_ACCESS_TOKEN_MINUTES", 15)),
        "JWT_REFRESH_TOKEN_EXPIRES": timedelta(days=positive_int("JWT_REFRESH_TOKEN_DAYS", 30)),
        # Tokens are only read from the Authorization header.
        "JWT_TOKEN_LOCATION": ["headers"],
        "CORS_ORIGINS": [o.strip() for o in origins.split(",") if o.strip()],
    }
