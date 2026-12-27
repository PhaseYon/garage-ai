import os
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.db import get_session
from garage_ebay.main import app
from garage_ebay.models import Item
from garage_ebay.services import claude, research

API_DIR = Path(__file__).resolve().parents[1]

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://garage:garage@localhost:5432/garage_ebay_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL


def _create_database_if_missing(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")

    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": target.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    _create_database_if_missing(TEST_DATABASE_URL)
    config = Config(API_DIR / "alembic.ini")
    config.attributes["database_url"] = TEST_DATABASE_URL
    config.attributes["configure_logger"] = False
    command.downgrade(config, "base")
    command.upgrade(config, "head")

    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as conn:
        outer = conn.begin()
        yield conn
        outer.rollback()


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def item(session: Session) -> Item:
    item = Item(upc="012345678905")
    session.add(item)
    session.commit()
    return item


@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(get_settings(), "photo_dir", tmp_path / "photos")
    monkeypatch.setattr(get_settings(), "anthropic_api_key", None)
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
    claude.get_client.cache_clear()
    monkeypatch.setattr(research, "lookup_product", AsyncMock(return_value=None))


@pytest.fixture
def client(
    session: Session, connection: Connection, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    def override_get_session() -> Iterator[Session]:
        yield session

    monkeypatch.setattr(research, "get_engine", lambda: connection)
    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
