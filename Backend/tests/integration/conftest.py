"""Integration tests run the real Alembic migrations against TEST_DATABASE_URL (PostgreSQL).

The test database is wiped at the start of the session, so it must be a separate database whose
name ends in `_test`. Tests are skipped when TEST_DATABASE_URL is not set.
"""
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _test_url() -> str:
    from app.config import settings

    url = settings.test_database_url
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    if not (make_url(url).database or "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must point to a database whose name ends in _test", returncode=2)
    if url == settings.database_url:
        pytest.exit("TEST_DATABASE_URL must differ from DATABASE_URL", returncode=2)
    return url


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))  # configparser escaping
    return cfg


def reset_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


@pytest.fixture(scope="session")
def db_url() -> str:
    return _test_url()


@pytest.fixture(scope="session")
def engine(db_url: str) -> Iterator[Engine]:
    eng = create_engine(db_url)
    reset_schema(eng)
    command.upgrade(alembic_config(db_url), "head")
    yield eng
    eng.dispose()


@pytest.fixture
def conn(engine: Engine) -> Iterator[Connection]:
    """A connection inside a transaction that is rolled back after the test."""
    with engine.connect() as connection:
        trans = connection.begin()
        yield connection
        trans.rollback()


@pytest.fixture
def client(conn: Connection, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """API client whose database work happens inside the test's rolled-back transaction.
    Background analysis is off (uploads stay Pending); use the `analysis` fixture to turn it on."""
    from app.analysis import jobs
    from app.database import get_db
    from app.main import app
    from app.rate_limit import rate_limit

    monkeypatch.setattr(jobs, "run_analysis", lambda submission_id: None)

    def test_db() -> Iterator[Session]:
        with Session(bind=conn, join_transaction_mode="create_savepoint") as session:
            yield session

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[rate_limit] = lambda: None  # suites make more than 50 calls a minute
    yield TestClient(app)
    app.dependency_overrides.clear()
