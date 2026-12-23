"""Settings, read once from backend/.env."""

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from sqlalchemy import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    ai_mode: str
    llm_api_key: str
    llm_model: str
    database_url: URL
    test_database_url: URL
    session_secret: str
    timezone: ZoneInfo
    max_message_chars: int
    rate_limit_per_hour: int


def _database_url(name: str) -> URL:
    value = os.getenv(name, "")
    if not value.startswith("postgresql+psycopg://"):
        raise ValueError(f"{name} must start with postgresql+psycopg://. See backend/.env.example")
    return make_url(value)


def load_settings() -> Settings:
    ai_mode = os.getenv("AI_MODE", "mock")
    if ai_mode not in ("mock", "live"):
        raise ValueError("AI_MODE must be mock or live")

    database_url = _database_url("DATABASE_URL")
    password = os.getenv("DATABASE_PASSWORD", "")
    if password:
        database_url = database_url.set(password=password)

    return Settings(
        ai_mode=ai_mode,
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", ""),
        database_url=database_url,
        test_database_url=_database_url("TEST_DATABASE_URL"),
        session_secret=os.getenv("SESSION_SECRET", ""),
        timezone=ZoneInfo(os.getenv("BUSINESS_TIMEZONE", "Asia/Karachi")),
        max_message_chars=int(os.getenv("MAX_MESSAGE_CHARS", "1000")),
        rate_limit_per_hour=int(os.getenv("RATE_LIMIT_PER_HOUR", "60")),
    )


settings = load_settings()
