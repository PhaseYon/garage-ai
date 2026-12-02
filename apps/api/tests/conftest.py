"""Test setup: a separate test database, built by our migrations, rolled back after each test.

How the tests work (read this once and every test reads like its name):

- **Fixtures.** pytest fills in a test's parameters by name from the functions below marked
  @pytest.fixture. A test that takes `client` gets a ready-to-use API client; one that takes
  `session` gets a database session. pytest builds them before the test and cleans up after.
- **A real database, no mocks.** Tests run against real Postgres (the `garage_ebay_test`
  database in Docker), so SQL, constraints and locks behave exactly as in production.
  Only outside services (eBay, later) will be faked.
- **Every test starts empty.** Each test runs inside one database transaction that is
  rolled back at the end, so nothing a test writes survives into the next one.
- **The API runs in-process.** `client` calls the FastAPI app directly, without starting a
  server, with the app's database session swapped for the test's.
"""

import os  # read TEST_DATABASE_URL from the environment
from collections.abc import Iterator  # type for fixtures that yield
from pathlib import Path  # find alembic.ini relative to this file

import pytest  # test framework: fixtures, parametrize, assertions
from alembic import command  # run Alembic commands (upgrade, downgrade) from Python
from alembic.config import Config  # load alembic.ini
from fastapi.testclient import TestClient  # calls the app like an HTTP client, in-process
from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from garage_ebay.db import get_session  # the dependency the tests replace
from garage_ebay.main import app

API_DIR = Path(__file__).resolve().parents[1]  # apps/api/
# A separate database, so tests never touch your dev data
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://garage:garage@localhost:5432/garage_ebay_test",
)


def _create_database_if_missing(url: str) -> None:
    target = make_url(url)  # parse the URL so its parts can be swapped
    # CREATE DATABASE can't run inside a transaction, so connect to the default
    # "postgres" database in autocommit mode (each statement saved at once, no transaction).
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": target.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()  # close its connections; it's not needed again


# scope="session": built once per `pytest` run and shared by all tests, because
# rebuilding the schema for every test would be slow.
@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Once per test run: fresh schema built by running every migration down and up."""
    _create_database_if_missing(TEST_DATABASE_URL)
    config = Config(API_DIR / "alembic.ini")
    config.attributes["database_url"] = TEST_DATABASE_URL  # read by migrations/env.py
    config.attributes["configure_logger"] = False  # keep Alembic quiet during tests
    # Down then up: wipes old tables and proves both directions of every migration work
    command.downgrade(config, "base")
    command.upgrade(config, "head")

    engine = create_engine(TEST_DATABASE_URL)
    yield engine  # tests run here
    engine.dispose()


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    """Each test runs inside one transaction that is rolled back at the end."""
    with engine.connect() as conn:
        outer = conn.begin()
        yield conn
        outer.rollback()  # undoes everything the test wrote


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    # The app's commit() only releases a savepoint (a checkpoint inside the outer
    # transaction), so code under test can commit normally and still be rolled back.
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """The API, using the test's session instead of the real database connection."""

    def override_get_session() -> Iterator[Session]:
        yield session

    # dependency_overrides: FastAPI's built-in way to swap a dependency in tests
    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()  # don't leak the swap into other tests
