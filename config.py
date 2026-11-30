"""Application configuration, driven by environment variables."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

try:  # optional: load a local .env file during development
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:  # pragma: no cover
    pass


def _bool(name, default):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _database_url():
    url = os.environ.get("DATABASE_URL")
    if url:
        # Heroku/Render style URLs use the legacy "postgres://" scheme
        return url.replace("postgres://", "postgresql://", 1) if url.startswith("postgres://") else url
    (BASE_DIR / "instance").mkdir(exist_ok=True)
    return "sqlite:///" + str(BASE_DIR / "instance" / "netguard.db")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # --- monitoring -------------------------------------------------------
    MONITOR_MODE = os.environ.get("MONITOR_MODE", "demo").lower()  # demo | live
    ALLOW_LIVE_CAPTURE = _bool("ALLOW_LIVE_CAPTURE", True)
    MONITOR_INTERFACE = os.environ.get("MONITOR_INTERFACE") or None
    TICK_SECONDS = float(os.environ.get("TICK_SECONDS", 3))
    AUTO_START_MONITORING = _bool("AUTO_START_MONITORING", True)
    SEED_DEMO_HISTORY = _bool("SEED_DEMO_HISTORY", True)
    DEMO_ATTACK_PROBABILITY = float(os.environ.get("DEMO_ATTACK_PROBABILITY", 0.05))
    ALERT_COOLDOWN_SECONDS = int(os.environ.get("ALERT_COOLDOWN_SECONDS", 45))

    # --- storage limits ---------------------------------------------------
    MAX_PERSISTED_PACKETS_PER_TICK = int(os.environ.get("MAX_PERSISTED_PACKETS_PER_TICK", 250))
    MAX_TRAFFIC_ROWS = int(os.environ.get("MAX_TRAFFIC_ROWS", 150000))
    RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", 7))

    MODEL_DIR = str(BASE_DIR / "ml_models")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", True)
    # Cloud hosts cannot see your home/office LAN, so live capture is off by default.
    ALLOW_LIVE_CAPTURE = _bool("ALLOW_LIVE_CAPTURE", False)

    def __init__(self):  # pragma: no cover - guard rail
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY must be set in production (sessions break across restarts otherwise).")


class TestingConfig(Config):
    TESTING = True
    AUTO_START_MONITORING = False
    SEED_DEMO_HISTORY = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + str(BASE_DIR / "instance" / "test.db")


def get_config(name=None):
    name = (name or os.environ.get("APP_ENV") or "development").lower()
    if name.startswith("prod"):
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY environment variable is required when APP_ENV=production.")
        return ProductionConfig
    if name.startswith("test"):
        return TestingConfig
    return DevelopmentConfig
