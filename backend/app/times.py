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


def in_words(value: datetime | str | None) -> str | None:
    """For the owner to read: Thu 24 Dec, 3:00 pm"""
    if value is None:
        return None
    at = from_api(value) if isinstance(value, str) else local(value)
    return f"{day_in_words(at.date())}, {clock(at.time())}"


def day_in_words(value: date) -> str:
    return f"{value:%a} {value.day} {value:%b}"


def clock(value: time) -> str:
    return f"{value.hour % 12 or 12}:{value:%M} {'am' if value.hour < 12 else 'pm'}"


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
