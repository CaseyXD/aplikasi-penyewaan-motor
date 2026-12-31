"""Application configuration and security settings."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
if os.getenv("APP_ENV", "").strip().lower() != "production":
    load_dotenv(BASE_DIR / ".env", interpolate=False)

APP_NAME: str = "BaliRide Admin — Sistem Penyewaan Motor Bali"
APP_VERSION: str = "0.1.0-admin-dashboard"
ENVIRONMENT = os.getenv("APP_ENV", "production").strip().lower()
if ENVIRONMENT not in {"production", "development"}:
    raise RuntimeError("APP_ENV harus production atau development.")
DEMO_MODE = ENVIRONMENT == "development"
APP_ORIGIN = os.getenv("APP_ORIGIN", "").strip().lower().rstrip("/")

# Local SQLite database stored inside the project workspace under database/
DATABASE_DIR: Path = BASE_DIR / "database"
DB_PATH: Path = Path(os.getenv("DB_PATH", str(DATABASE_DIR / "rental_motor_bali.db")))

if DB_PATH.resolve().is_relative_to((BASE_DIR / "static").resolve()):
    raise RuntimeError("DB_PATH tidak boleh berada di folder static.")

SECRET_KEY = os.getenv("APP_SECRET_KEY", "").strip()
if DEMO_MODE and not SECRET_KEY:
    SECRET_KEY = secrets.token_urlsafe(48)


def validate_server_config():
    if DEMO_MODE:
        return
    if (len(SECRET_KEY) < 32 or len(set(SECRET_KEY)) < 12
            or SECRET_KEY == "ganti-dengan-secret-key-acak-yang-kuat"):
        raise RuntimeError("Atur APP_SECRET_KEY acak yang privat (minimal 32 karakter).")
    origin = urlsplit(APP_ORIGIN)
    if (origin.scheme != "https" or not origin.hostname or origin.username is not None
            or origin.path or origin.query or origin.fragment or "*" in APP_ORIGIN
            or origin.netloc != origin.hostname + (f":{origin.port}" if origin.port else "")):
        raise RuntimeError("Atur APP_ORIGIN ke URL HTTPS publik tanpa path.")

# Rate limiting configuration (requests per window per client IP)
RATE_LIMIT_MAX_REQUESTS: int = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "120"))
RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

HOST: str = os.getenv("APP_HOST", "127.0.0.1" if DEMO_MODE else "0.0.0.0")
PORT: int = int(os.getenv("PORT") or os.getenv("APP_PORT", "8000"))

# Active buyer demo profile (User Pembeli)
DEFAULT_BUYER_USERNAME: str = "Krishna_KC"
DEFAULT_BUYER_EMAIL: str = "krishna_kc@baliride.id"
DEFAULT_BUYER_PHONE: str = "081234567891"

# Uploaded motor images storage (served under /static/uploads/motors)
MOTOR_UPLOAD_DIR: Path = BASE_DIR / "static" / "uploads" / "motors"
MAX_MOTOR_IMAGES: int = 9
MAX_IMAGE_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB per image
MAX_DESCRIPTION_WORDS: int = 500
