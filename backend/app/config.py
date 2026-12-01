"""UNIXE backend settings (pydantic-settings, loaded from env / .env)."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    BOT_TOKEN: str = ""
    BOT_USERNAME: str = ""
    MINI_APP_URL: str = ""

    DATABASE_URL: str = "sqlite:///./unixe.db"
    JWT_SECRET: str = "change-me-in-production"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    ADMIN_IDS: str = ""  # comma-separated Telegram user ids

    MONETAG_ZONE_ID: str = "12395796"
    MONETAG_POSTBACK_SECRET: str = ""

    WEBHOOK_URL: str = ""
    REDIS_URL: str = ""
    CORS_ORIGINS: str = "https://web.telegram.org,http://localhost:3000,http://localhost:5173"

    @property
    def admin_ids(self) -> set[int]:
        ids: set[int] = set()
        for part in self.ADMIN_IDS.split(","):
            part = part.strip()
            if part.isdigit():
                ids.add(int(part))
        return ids

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
