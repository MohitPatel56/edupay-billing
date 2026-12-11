"""Configuration loader for EduPay Billing.

Reads environment variables and `.env` file without requiring external packages.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
DATABASE_DIR = BASE_DIR / "database"


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


class Config:
    APP_NAME: str = os.environ.get("APP_NAME", "EduPay Billing")
    HOST_AUTHOR: str = os.environ.get("HOST_AUTHOR", "Mohit Patel")
    HOST: str = os.environ.get("HOST", "127.0.0.1")
    PORT: int = int(os.environ.get("PORT", "8080"))
    JWT_SECRET: str = os.environ.get("JWT_SECRET", "edupay-dev-secret-change-in-production")
    JWT_EXPIRY_HOURS: int = int(os.environ.get("JWT_EXPIRY_HOURS", "24"))
    DB_ENGINE: str = os.environ.get("DB_ENGINE", "sqlite").lower()
    SQLITE_DB_PATH: Path = (BASE_DIR / os.environ.get("SQLITE_DB_PATH", "database/edupay.db")).resolve()
    SCHEMA_SQL_PATH: Path = DATABASE_DIR / "sqlite_schema.sql"
