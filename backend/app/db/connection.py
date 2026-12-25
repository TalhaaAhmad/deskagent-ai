"""Opening the database, and saving several changes together."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import settings

# A small pool, because the whole team shares a limited number of Supabase connections.
engine = create_engine(
    settings.database_url, pool_size=3, max_overflow=2, pool_pre_ping=True, connect_args={"connect_timeout": 10}
)

BOOKING_LOCK = 1

# If our connection drops while we hold the lock, the database gives it up by itself,
# so one lost connection can't stop every other customer from booking.
TAKE_LOCK = text(
    "SELECT set_config('idle_in_transaction_session_timeout', '15s', true),"
    " set_config('lock_timeout', '20s', true), pg_advisory_xact_lock(:key)"
)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session for each request."""
    with Session(engine) as db:
        yield db


@contextmanager
def transaction(db: Session, lock: bool = False) -> Iterator[None]:
    """Save everything inside the block, or nothing.

    Use lock=True to confirm, assign, move or cancel a request. Only one of those runs
    at a time, so two customers can't both get the last free slot or the last item.
    """
    try:
        if lock:
            db.execute(TAKE_LOCK, {"key": BOOKING_LOCK})
            db.expire_all()  # forget anything read before we had the lock
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise
