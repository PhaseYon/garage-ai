"""Test setup: a separate test database, built by our migrations, rolled back after each test.

DEVELOPER NOTICE: read this once, and every test reads like its name
--------------------------------------------------------------------
Automated test. A function that runs part of the app and checks the result, e.g.
"scanning a bad barcode returns 422 and saves nothing". `uv run pytest` runs all of them
in about a second, so every change is checked against everything that worked before.

Fixtures. pytest fills in a test's parameters by name from the functions below marked
@pytest.fixture. A test that takes `client` gets a ready-to-use API client; one that
takes `session` gets a database session. pytest builds them before the test and cleans
up after. Chain: engine (once per run) -> connection (per test) -> session -> client.

Mocks vs a real database. A mock is a fake stand-in, e.g. a pretend eBay that returns
canned answers. For the database we use real Postgres (the garage_ebay_test database in
Docker), so SQL, constraints and locks behave exactly as in production. Only outside
services (eBay, later) will be faked.

Isolation. Each test runs inside one database transaction that is rolled back at the
end, so nothing a test writes survives into the next one, and tests can run in any
order. A savepoint is a checkpoint inside that transaction: the app's own commit() only
commits up to the savepoint, so the final rollback still undoes it.

In-process API. `client` calls the FastAPI app directly in memory, without starting a
server, and with the app's database session swapped for the test's.
"""

import os
# What: access to environment variables.
# Used for: TEST_DATABASE_URL, if you set one.
# Why: lets CI or another machine point tests at a different database.

from collections.abc import Iterator
# What: the type hint for a function that `yield`s.
# Used for: fixtures that set up, yield, then clean up.
# Why: mypy needs it for the fixtures below.

from pathlib import Path
# What: file-path handling.
# Used for: finding alembic.ini relative to this file.
# Why: tests then work no matter which folder you run pytest from.

import pytest
# What: the test framework.
# Used for: @pytest.fixture here; parametrize and assertions in the test files.
# Why: the standard for Python; plain `assert` statements give detailed failure messages.

from alembic import command
from alembic.config import Config
# What: run Alembic commands from Python, and load alembic.ini.
# Used for: building the test database's tables with our migrations.
# Why: tests then exercise the real migrations, not a shortcut that could differ.

from fastapi.testclient import TestClient
# What: FastAPI's test client.
# Used for: client.post("/items/scan", json={...}) without a running server.
# Why: requests go straight into the app in memory: fast and no port needed.

from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.orm import Session
# What: SQLAlchemy connection types and helpers, and the session type.
# Used for: create_engine = connect. make_url = parse a database URL. text = raw SQL.
#   Session = the database session handed to tests and to the app.
# Why: creating a database needs a raw SQL statement and a separate connection.

from garage_ebay.db import get_session
from garage_ebay.main import app
# What: the app, and the session provider the tests replace.
# Used for: the client fixture.
# Why: swapping get_session points the app at the test database.

API_DIR = Path(__file__).resolve().parents[1]
# What: the apps/api/ folder.
# Used for: locating alembic.ini.
# Why: parents[1] = two levels up from this file: tests/ -> apps/api/.

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://garage:garage@localhost:5432/garage_ebay_test",
)
# What: the test database's address.
# Used for: every test. Defaults to garage_ebay_test in the Docker Postgres.
# Why: a separate database, so tests never touch your dev data.
# Syntax: os.environ.get("NAME", default) -> the variable's value, or the default if unset.


def _create_database_if_missing(url: str) -> None:
    # What: creates the test database if it doesn't exist yet.
    # Used for: the first test run on a machine; later runs find it already there.
    # Why: no manual setup step before running tests.
    target = make_url(url)  # parse the URL, so parts can be swapped
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    # CREATE DATABASE can't run inside a transaction, so connect to the default
    # "postgres" database in autocommit mode (each statement saved at once, no transaction).

    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": target.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()  # close its connections; it's not needed again


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    # What: the test database, with a fresh schema.
    # Used for: shared by every test in the run.
    # Why: scope="session" builds it once per `pytest` run; rebuilding per test would be slow.
    #   Down-then-up wipes old tables and proves both directions of every migration work.
    # Syntax: code before `yield` = setup; `yield engine` = tests run; after = cleanup.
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


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    # What: one database connection per test, inside a transaction.
    # Used for: the session fixture below.
    # Why: rolling the transaction back at the end undoes everything the test wrote.
    """Each test runs inside one transaction that is rolled back at the end."""
    with engine.connect() as conn:
        outer = conn.begin()
        yield conn
        outer.rollback()


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    # What: a database session for the test.
    # Used for: tests that set up or inspect rows directly, e.g. session.add(Item(...)).
    # Why: code under test can call commit() normally: in this mode commit() only closes a
    #   savepoint (a checkpoint inside the outer transaction), which is still rolled back.
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    # What: an API client wired to the test database.
    # Used for: client.get("/items"), client.post("/items/scan", json={...}).
    # Why: the API and the test share one session, so the test sees what the API wrote.
    # Syntax: app.dependency_overrides[get_session] = f -> wherever the app asks for
    #   get_session, FastAPI calls f instead. .clear() undoes the swap after the test.
    """The API, using the test's session instead of the real database connection."""

    def override_get_session() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
