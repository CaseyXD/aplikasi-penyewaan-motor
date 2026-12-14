"""Application configuration and security settings."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_NAME: str = "BaliRide Admin — Sistem Penyewaan Motor Bali"
APP_VERSION: str = "0.1.0-admin-dashboard"
ENVIRONMENT: str = os.getenv("APP_ENV", "development")

# Local SQLite database stored inside the project workspace under database/
DATABASE_DIR: Path = BASE_DIR / "database"
DB_PATH: Path = Path(os.getenv("DB_PATH", str(DATABASE_DIR / "rental_motor_bali.db")))

# Ephemeral fallback secret for local dev only; production must set APP_SECRET_KEY in .env
SECRET_KEY: str = os.getenv("APP_SECRET_KEY") or secrets.token_urlsafe(48)

# Rate limiting configuration (requests per window per client IP)
RATE_LIMIT_MAX_REQUESTS: int = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "120"))
RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

HOST: str = os.getenv("APP_HOST", "127.0.0.1")
PORT: int = int(os.getenv("APP_PORT", "8000"))

# Active buyer demo profile (User Pembeli)
DEFAULT_BUYER_USERNAME: str = "Krishna_KC"
DEFAULT_BUYER_EMAIL: str = "krishna_kc@baliride.id"
DEFAULT_BUYER_PHONE: str = "081234567891"

# Uploaded motor images storage (served under /static/uploads/motors)
MOTOR_UPLOAD_DIR: Path = BASE_DIR / "static" / "uploads" / "motors"
MAX_MOTOR_IMAGES: int = 9
MAX_IMAGE_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB per image
MAX_DESCRIPTION_WORDS: int = 500
