"""Application configuration using pydantic-settings."""

from pydantic_settings import BaseSettings
from functools import lru_cache
import os


class Settings(BaseSettings):
    """Central configuration for the Job Tracker application."""

    # ── Telegram ────────────────────────────────────────────
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # ── Database ────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./data/jobs.db"

    # ── Scraper ─────────────────────────────────────────────
    scrape_interval_minutes: int = 30
    headless_browser: bool = True

    # ── Logging ─────────────────────────────────────────────
    log_level: str = "INFO"

    # ── App ─────────────────────────────────────────────────
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_env: str = "development"

    # ── Paths ───────────────────────────────────────────────
    @property
    def data_dir(self) -> str:
        return os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

    @property
    def static_dir(self) -> str:
        return os.path.join(os.path.dirname(__file__), "static")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
