"""PostgreSQL keeps exact moments. The API sends them in the business's local time."""

from datetime import datetime

from app.config import settings


def to_api(value: datetime | None) -> str | None:
    """Such as 2026-12-24T15:00:00+05:00"""
    if value is None:
        return None
    return value.astimezone(settings.timezone).isoformat(timespec="seconds")
