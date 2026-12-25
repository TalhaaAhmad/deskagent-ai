"""PostgreSQL keeps exact moments. The API sends them in the business's local time."""

from datetime import date, datetime, time, timedelta

from app.config import settings


def now() -> datetime:
    """Always use this for the current time, so the tests can choose it."""
    return datetime.now(settings.timezone)


def to_api(value: datetime | None) -> str | None:
    """Such as 2026-12-24T15:00:00+05:00"""
    if value is None:
        return None
    return value.astimezone(settings.timezone).isoformat(timespec="seconds")


def from_api(value: str) -> datetime:
    """The opposite of to_api. A time without an offset is local time. Raises ValueError."""
    return local(datetime.fromisoformat(value))


def local(value: datetime) -> datetime:
    """The same moment on the business's clock. A time without an offset is already local."""
    return value.replace(tzinfo=settings.timezone) if value.tzinfo is None else value.astimezone(settings.timezone)


def day_range(first: date, days: int = 1) -> tuple[datetime, datetime]:
    """The moment the first day starts, and the moment the last one ends."""
    start = datetime.combine(first, time(), settings.timezone)
    return start, start + timedelta(days=days)
