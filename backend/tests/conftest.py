import json
import os
from datetime import date, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import times
from app.config import settings
from app.db.connection import get_db, make_engine
from app.db.models import Base
from app.db.seed import seed
from app.main import app
from app.routes.auth import signed_in
from app.services import reference

BACKEND = Path(__file__).resolve().parent.parent
TODAY = date(2026, 12, 23)  # a Wednesday
NOW = datetime(2026, 12, 23, 13, 0, tzinfo=settings.timezone)


@pytest.fixture(scope="session")
def database_url():
    """With pytest -n 4, each worker gets its own database, so they never empty each other's."""
    worker = os.getenv("PYTEST_XDIST_WORKER")
    if not worker:
        return settings.test_database_url
    name = f"deskagent_{worker}_test"
    admin = create_engine(settings.test_database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        if not connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}):
            connection.execute(text(f"CREATE DATABASE {name}"))
    admin.dispose()
    return settings.test_database_url.set(database=name)


@pytest.fixture(scope="session")
def alembic_config(database_url):
    config = Config(BACKEND / "alembic.ini")
    config.attributes["url"] = database_url
    config.attributes["log"] = False
    return config


@pytest.fixture(scope="session")
def engine(alembic_config, database_url):
    """The tests empty this database, so ask the server which one answered before anything else."""
    engine = make_engine(database_url, pool_size=1, max_overflow=4, connect_args={"connect_timeout": 30})

    @event.listens_for(engine, "connect")
    def give_up_after_a_dropped_connection(connection, _):
        """Otherwise it could keep a table locked for the next run."""
        connection.execute("SET idle_in_transaction_session_timeout = '30s'")

    try:
        with engine.connect() as connection:
            name = connection.scalar(text("SELECT current_database()"))
    except OperationalError:
        pytest.exit("Can't open the test database. See Tests in backend/AGENTS.md", returncode=1)
    if not name.endswith("_test"):
        pytest.exit(f"The tests empty their database, and {name} doesn't end in _test", returncode=1)
    command.upgrade(alembic_config, "head")
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def reset(engine) -> str:
    """One SQL script that empties every table and loads the sample data. Quick on a far away server."""
    tables = [table.name for table in Base.metadata.sorted_tables]
    empty = f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE;"
    script = [empty]
    with Session(engine) as db:
        db.execute(text(empty))
        db.commit()
        seed(db, TODAY)
        for table in Base.metadata.sorted_tables:
            row = func.to_jsonb(table.table_valued())
            rows = db.scalar(select(func.jsonb_agg(row)).select_from(table))
            if rows:
                data = json.dumps(rows).replace("'", "''")
                script.append(
                    f"INSERT INTO {table.name} SELECT * FROM jsonb_populate_recordset(NULL::{table.name}, '{data}');"
                    f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), {max(r['id'] for r in rows)});"
                )
    return "\n".join(script)


@pytest.fixture
def clean(engine, reset, monkeypatch):
    """The sample data and nothing else, at 1 pm on Wednesday 23 December 2026."""
    monkeypatch.setattr(times, "now", lambda: NOW)
    reference.forget()
    with engine.connect() as connection:
        with connection.connection.cursor() as cursor:
            cursor.execute(f"BEGIN; {reset} COMMIT;")


@pytest.fixture
def db(engine, clean):
    with Session(engine) as session:
        yield session


@pytest.fixture
def visitor(engine, clean):
    """The API on the test database, for someone who hasn't signed in. Your own data is never touched."""

    def test_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def client(visitor):
    """The same, but signed in as the owner."""
    app.dependency_overrides[signed_in] = lambda: {"id": 1, "name": "Owner", "email": "owner@example.com", "role": "owner"}
    return visitor
