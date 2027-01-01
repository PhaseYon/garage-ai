import io
import os
import socket
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import requests
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from moto import mock_aws
from PIL import Image
from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from garage_ebay import main
from garage_ebay.config import get_settings
from garage_ebay.db import get_session
from garage_ebay.lambdas import api, pricing
from garage_ebay.main import app
from garage_ebay.models import Garage, Item, ItemStatus, Photo
from garage_ebay.services import market, queue
from garage_ebay.services.garages import app_owner, next_number, start_garage
from garage_ebay.services.queue import sqs_client
from garage_ebay.services.sites import Site
from garage_ebay.services.storage import s3_client

API_DIR = Path(__file__).resolve().parents[1]
BUCKET = "boxes"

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


def jpeg(width: int = 40, height: int = 30, **metadata: Any) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (width, height), "red").save(output, "JPEG", **metadata)
    return output.getvalue()


@pytest.fixture
def garage(session: Session) -> Garage:
    garage = start_garage(session, "Test garage", app_owner()).garage
    garage.ships_from = "Springfield, IL"
    session.commit()
    return garage


def add_item(
    session: Session, garage: Garage, status: ItemStatus = ItemStatus.SCANNED, **fields: Any
) -> Item:
    item = Item(garage=garage, number=next_number(session, garage), status=status, **fields)
    session.add(item)
    session.commit()
    return item


def ready_item(session: Session, garage: Garage, **fields: Any) -> Item:
    values = {
        "status": ItemStatus.READY,
        "title": "Sony headphones",
        "category_id": "112529",
        "brand": "Sony",
        "item_type": "Headphones",
        "market_price": 62,
        "photos": [Photo()],
        **fields,
    }
    return add_item(session, garage, **values)


def export(client: TestClient, *items: Item, **options: Any) -> Any:
    return client.post("/exports", json={"ids": [str(item.id) for item in items]}, **options)


@pytest.fixture
def item(session: Session, garage: Garage) -> Item:
    return add_item(session, garage)


class FakeSites:
    def __init__(self) -> None:
        self.replies: dict[str, list[httpx.Response]] = {}
        self.requests: list[httpx.Request] = []

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        replies = self.replies.get(request.url.path)
        return replies.pop(0) if replies else httpx.Response(404, json={})

    @property
    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]


@pytest.fixture(autouse=True)
def sites(monkeypatch: pytest.MonkeyPatch) -> FakeSites:
    fake = FakeSites()
    for name in ("SOLDCOMPS", "COMPSAPI", "RATES"):
        site = Site(name, "https://example.com", per_minute=60)
        site.client = httpx.AsyncClient(
            base_url="https://example.com", transport=httpx.MockTransport(fake.answer)
        )
        monkeypatch.setattr(market, name, site)
    return fake


@pytest.fixture(autouse=True)
def no_internet(monkeypatch: pytest.MonkeyPatch) -> None:
    find_address = socket.getaddrinfo

    def only_the_database(host: Any, *args: Any, **kwargs: Any) -> Any:
        if host != make_url(TEST_DATABASE_URL).host:
            raise AssertionError(f"Tests must never contact {host}")
        return find_address(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", only_the_database)


@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for module in (main, api, pricing):
        monkeypatch.setattr(module, "start_monitoring", lambda: None)
    monkeypatch.setattr(get_settings(), "auth", "local")
    monkeypatch.setattr(get_settings(), "photo_dir", tmp_path / "photos")
    monkeypatch.setattr(get_settings(), "anthropic_api_key", None)
    monkeypatch.setattr(get_settings(), "s3_bucket", None)
    monkeypatch.setattr(get_settings(), "clerk_secret_key", None)
    monkeypatch.setattr(get_settings(), "queue_url", None)
    monkeypatch.setattr(get_settings(), "soldcomps_api_key", "sold-key")
    monkeypatch.setattr(get_settings(), "compsapi_api_key", "comps-key")


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(queue, "SQS_DELAY_SECONDS", (0, 900))
    with mock_aws():
        s3_client.cache_clear()
        sqs_client.cache_clear()
        where = {"LocationConstraint": get_settings().aws_region}
        s3_client().create_bucket(Bucket=BUCKET, CreateBucketConfiguration=where)
        monkeypatch.setattr(get_settings(), "s3_bucket", BUCKET)
        queue_url = sqs_client().create_queue(QueueName="boxes")["QueueUrl"]
        monkeypatch.setattr(get_settings(), "queue_url", queue_url)
        yield
    s3_client.cache_clear()
    sqs_client.cache_clear()


def upload(client: TestClient, photo: bytes) -> str:
    link = client.post("/uploads").json()
    files = {"file": ("photo.jpg", photo)}
    if link["url"].startswith("https://"):
        assert requests.post(link["url"], data=link["fields"], files=files).status_code == 204
    else:
        url = link["url"].removeprefix("/api")
        assert client.post(url, data=link["fields"], files=files).status_code == 204
    upload_id: str = link["id"]
    return upload_id


def run_pricing() -> None:
    while (
        messages := sqs_client().receive_message(QueueUrl=get_settings().queue_url).get("Messages")
    ):
        for message in messages:
            pricing.handler({"Records": [{"body": message["Body"]}]}, None)
            sqs_client().delete_message(
                QueueUrl=get_settings().queue_url, ReceiptHandle=message["ReceiptHandle"]
            )


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    def override_get_session() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
