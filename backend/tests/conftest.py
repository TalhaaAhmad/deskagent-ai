from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.config import settings
from app.db.connection import get_db
from app.db.models import Base
from app.db.seed import seed
from app.main import app

BACKEND = Path(__file__).resolve().parent.parent
TODAY = date(2026, 12, 23)


@pytest.fixture(scope="session")
def alembic_config():
    """Points at the test database. The tests empty it, so refuse anything that could be real."""
    url = settings.test_database_url
    if url.host not in ("127.0.0.1", "localhost") or not url.database.endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must be on this computer, with a name ending in _test", returncode=1)
    config = Config(BACKEND / "alembic.ini")
    config.attributes["url"] = url
    config.attributes["log"] = False
    return config


@pytest.fixture(scope="session")
def engine(alembic_config):
    engine = create_engine(alembic_config.attributes["url"], connect_args={"connect_timeout": 5})
    try:
        engine.connect().close()
    except OperationalError:
        pytest.exit("Can't open the test database. Start PostgreSQL, then run backend/setup.sql once", returncode=1)
    command.upgrade(alembic_config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def clean(engine):
    """Empty every table and load the sample data again."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with Session(engine) as db:
        db.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        db.commit()
        seed(db, TODAY)


@pytest.fixture
def db(engine, clean):
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(engine, clean):
    """The API on the test database. Your own data is never touched."""

    def test_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
