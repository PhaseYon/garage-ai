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

Fixture chain: engine (once per run) -> connection (per test) -> session -> client.
"""

# What: access to environment variables.
# Used for: TEST_DATABASE_URL, if you set one.
# Why: lets CI or another machine point tests at a different database.
import os

# What: the type hint for a function that `yield`s.
# Used for: fixtures that set up, yield, then clean up.
# Why: mypy needs it for the fixtures below.
from collections.abc import Iterator

# What: file-path handling.
# Used for: finding alembic.ini relative to this file.
# Why: tests then work no matter which folder you run pytest from.
from pathlib import Path

# What: the test framework.
# Used for: @pytest.fixture here; parametrize and assertions in the test files.
# Why: the standard for Python; plain `assert` statements give detailed failure messages.
import pytest

# What: run Alembic commands from Python, and load alembic.ini.
# Used for: building the test database's tables with our migrations.
# Why: tests then exercise the real migrations, not a shortcut that could differ.
from alembic import command
from alembic.config import Config

# What: FastAPI's test client.
# Used for: client.post("/items/scan", json={...}) without a running server.
# Why: requests go straight into the app in memory: fast and no port needed.
from fastapi.testclient import TestClient

# What: SQLAlchemy connection types and helpers, and the session type.
# Used for: create_engine = connect. make_url = parse a database URL. text = raw SQL.
#   Session = the database session handed to tests and to the app.
# Why: creating a database needs a raw SQL statement and a separate connection.
from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

# What: the app, and the session provider the tests replace.
# Used for: the client fixture.
# Why: swapping get_session points the app at the test database.
from garage_ebay.db import get_session
from garage_ebay.main import app

# What: the apps/api/ folder.
# Used for: locating alembic.ini.
# Why: parents[1] = two levels up from this file: tests/ -> apps/api/.
API_DIR = Path(__file__).resolve().parents[1]

# What: the test database's address.
# Used for: every test. Defaults to garage_ebay_test in the Docker Postgres.
# Why: a separate database, so tests never touch your dev data.
# Syntax: os.environ.get("NAME", default) -> the variable's value, or the default if unset.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://garage:garage@localhost:5432/garage_ebay_test",
)


# What: creates the test database if it doesn't exist yet.
# Used for: the first test run on a machine; later runs find it already there.
# Why: no manual setup step before running tests.
def _create_database_if_missing(url: str) -> None:
    target = make_url(url)  # parse the URL, so parts can be swapped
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


# What: the test database, with a fresh schema.
# Used for: shared by every test in the run.
# Why: scope="session" builds it once per `pytest` run; rebuilding per test would be slow.
#   Down-then-up wipes old tables and proves both directions of every migration work.
# Syntax: code before `yield` = setup; `yield engine` = tests run; after = cleanup.
@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Once per test run: fresh schema built by running every migration down and up."""
    _create_database_if_missing(TEST_DATABASE_URL)
    config = Config(API_DIR / "alembic.ini")
    config.attributes["database_url"] = TEST_DATABASE_URL  # read by migrations/env.py
    config.attributes["configure_logger"] = False  # keep Alembic quiet during tests
    command.downgrade(config, "base")
    command.upgrade(config, "head")

    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()


# What: one database connection per test, inside a transaction.
# Used for: the session fixture below.
# Why: rolling the transaction back at the end undoes everything the test wrote.
@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    """Each test runs inside one transaction that is rolled back at the end."""
    with engine.connect() as conn:
        outer = conn.begin()
        yield conn
        outer.rollback()


# What: a database session for the test.
# Used for: tests that set up or inspect rows directly, e.g. session.add(Item(...)).
# Why: code under test can call commit() normally: in this mode commit() only closes a
#   savepoint (a checkpoint inside the outer transaction), which is still rolled back.
@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        yield session


# What: an API client wired to the test database.
# Used for: client.get("/items"), client.post("/items/scan", json={...}).
# Why: the API and the test share one session, so the test sees what the API wrote.
# Syntax: app.dependency_overrides[get_session] = f -> wherever the app asks for
#   get_session, FastAPI calls f instead. .clear() undoes the swap after the test.
@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """The API, using the test's session instead of the real database connection."""

    def override_get_session() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
