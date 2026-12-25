"""Opening the database, and saving several changes together."""

import time
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import URL, Engine, create_engine, event, text
from sqlalchemy.exc import DisconnectionError
from sqlalchemy.orm import Session

from app.config import settings

QUIET = 20  # seconds after which a connection may have been closed by the other side


def make_engine(url: URL, **options) -> Engine:
    """An engine for a database that is far away, where every trip takes about a tenth of a second.

    Reading takes one trip, because it doesn't open a transaction. Saving always goes through
    transaction(), which does. A connection is only tested when nobody used it for a while.
    """
    engine = create_engine(url, isolation_level="AUTOCOMMIT", **options)

    @event.listens_for(engine, "checkin")
    def remember_when(_connection, record):
        record.info["used_at"] = time.monotonic()

    @event.listens_for(engine, "checkout")
    def test_after_a_while(connection, record, _proxy):
        if time.monotonic() - record.info.get("used_at", time.monotonic()) > QUIET:
            try:
                connection.execute("SELECT 1")
            except Exception as problem:
                raise DisconnectionError from problem  # the pool opens a new one

    return engine


# A small pool, because Supabase allows few connections.
engine = make_engine(settings.database_url, pool_size=3, max_overflow=2, connect_args={"connect_timeout": 10})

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
    """Save everything inside the block, or nothing. Never save anything outside one.

    Use lock=True to confirm, assign, move or cancel a request. Only one of those runs
    at a time, so two customers can't both get the last free slot or the last item.
    """
    db.rollback()  # ends the reading before this, and forgets what was read
    db.connection(execution_options={"isolation_level": "READ COMMITTED"})  # a real transaction, not AUTOCOMMIT
    try:
        if lock:
            db.execute(TAKE_LOCK, {"key": BOOKING_LOCK})
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise
