import asyncio
import io
import json
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Connection, Engine, text
from sqlalchemy.orm import Session

from garage_ebay.models import Item, ItemStatus, PriceRun, ResearchState
from garage_ebay.services import claude, research

lookup_product = research.lookup_product


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as conn:
        yield conn
        conn.rollback()
        conn.execute(text("TRUNCATE items, preferences CASCADE"))
        conn.commit()


def comparable(price: float, **changes: object) -> dict[str, object]:
    return {
        "title": "Sony WH-1000XM4",
        "url": "https://example.com/1",
        "source": "eBay",
        "total_price": price,
        "used": True,
        "reason": "Same model",
        **changes,
    }


def reply(*comparables: dict[str, object], stop_reason: str = "end_turn") -> SimpleNamespace:
    draft = {
        "title": "Sony WH-1000XM4 Wireless Headphones " + "Black " * 20,
        "paragraphs": ["Boxed <headphones>.", "Black."],
        "category_path": "Consumer Electronics > Portable Audio & Headphones > Headphones",
        "comparables": comparables,
    }
    texts = ["Let me search.", json.dumps(draft)]
    return SimpleNamespace(
        stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=t) for t in texts]
    )


class FakeClaude:
    api_key = "test"

    def __init__(self) -> None:
        self.replies: list[SimpleNamespace] = []
        self.requests: list[dict[str, Any]] = []
        self.beta = SimpleNamespace(messages=self)

    @asynccontextmanager
    async def stream(self, **request: Any) -> AsyncIterator[FakeClaude]:
        self.requests.append({**request, "messages": list(request["messages"])})
        yield self

    async def get_final_message(self) -> SimpleNamespace:
        return self.replies.pop(0)


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    fake = FakeClaude()
    monkeypatch.setattr(anthropic, "AsyncAnthropic", lambda api_key: fake)
    return fake


def current(client: TestClient, session: Session, item: Item) -> dict[str, Any]:
    session.expire_all()
    body: dict[str, Any] = client.get(f"/items/{item.id}").json()
    return body


def upload(client: TestClient, session: Session, item: Item) -> dict[str, Any]:
    photo = io.BytesIO()
    Image.new("RGB", (10, 10)).save(photo, "PNG")
    response = client.post(f"/items/{item.id}/photos", files={"file": photo.getvalue()})
    assert response.status_code == 201
    assert response.json()["research_state"] == "running"
    return current(client, session, item)


def test_first_photo_prices_and_describes_the_item(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    fake.replies = [
        reply(stop_reason="pause_turn"),
        reply(
            comparable(70),
            comparable(55),
            comparable(62.5),
            comparable(5, used=False),
            comparable(0),
            comparable(1, url="javascript:alert(1)"),
        ),
    ]

    body = upload(client, session, item)

    assert body["research_state"] == "ready"
    assert body["status"] == "awaiting_approval"
    assert body["market_price"] == "62.50"
    assert body["description"] == "Boxed <headphones>.\n\nBlack."
    assert body["category_id"] == "112529"
    assert len(body["title"]) <= 80
    assert len(body["price_runs"][0]["comparables"]) == 4
    assert [m["role"] for m in fake.requests[1]["messages"]] == ["user", "assistant"]


def test_too_few_comparables_is_low_confidence(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    fake.replies = [reply(), reply(comparable(50), comparable(60))]

    nothing = upload(client, session, item)
    assert (nothing["research_state"], nothing["market_price"]) == ("low_confidence", None)
    assert nothing["status"] == "photographed"

    retry = client.post(f"/items/{item.id}/research", json={"hint": "It's the XM4"})
    assert (retry.status_code, retry.json()["research_state"]) == (202, "running")
    some = current(client, session, item)
    assert (some["research_state"], some["market_price"]) == ("low_confidence", "55.00")
    assert "It's the XM4" in fake.requests[1]["messages"][0]["content"][-1]["text"]


def test_missing_credentials(client: TestClient, session: Session, item: Item) -> None:
    body = upload(client, session, item)

    assert body["research_state"] == "failed"
    assert body["research_error"] == claude.NO_CREDENTIALS


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens", "schema_enforcement_failed", ""])
def test_failed_attempt_leaves_the_item_alone_and_uses_no_retry(
    client: TestClient, session: Session, item: Item, fake: FakeClaude, stop_reason: str
) -> None:
    fake.replies = [reply(comparable(50), stop_reason=stop_reason)] if stop_reason else []

    body = upload(client, session, item)

    assert body["research_state"] == "failed"
    assert body["research_error"]
    assert (body["title"], body["price_runs"]) == (None, [])


def test_research_is_refused_when_not_allowed(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    def refusal() -> str:
        response = client.post(f"/items/{item.id}/research", json={})
        assert response.status_code == 409
        return str(response.json()["detail"])

    assert "photo" in refusal()

    fake.replies = [reply()]
    upload(client, session, item)
    item.research_state = ResearchState.RUNNING
    session.commit()
    assert "already" in refusal()

    item.research_state = ResearchState.READY
    item.price_runs += [PriceRun(comparables=[]) for _ in range(research.MAX_RUNS - 1)]
    session.commit()
    assert "retries" in refusal()


def test_owner_values_are_kept(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    typed = {"title": "Mine", "description": "Mine", "category_id": "1", "final_price": "20.00"}
    client.patch(f"/items/{item.id}", json=typed)
    fake.replies = [reply(comparable(50), comparable(60), comparable(70))]

    body = upload(client, session, item)

    assert {name: body[name] for name in typed} == typed
    assert (body["market_price"], body["price"]) == ("60.00", "20.00")


def test_item_exported_during_research_is_left_alone(
    client: TestClient, session: Session, item: Item, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def export_meanwhile(*_: object) -> claude.Draft:
        item.status = ItemStatus.EXPORTED
        session.commit()
        return claude.Draft.model_validate_json(reply(comparable(50)).content[-1].text)

    monkeypatch.setattr(research, "draft_listing", export_meanwhile)

    body = upload(client, session, item)

    assert (body["status"], body["research_state"]) == ("exported", "failed")
    assert (body["title"], body["price_runs"]) == (None, [])


def test_interrupted_research_fails_on_startup(
    client: TestClient, session: Session, item: Item
) -> None:
    item.research_state = ResearchState.RUNNING
    session.commit()

    with TestClient(client.app):
        body = current(client, session, item)

    assert body["research_state"] == "failed"
    assert "closed" in body["research_error"]


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(200, json={"items": [{"title": "Sony WH-1000XM4"}]}), "Sony WH-1000XM4"),
        (httpx.Response(200, json={"items": []}), None),
        (httpx.Response(200, text="oops"), None),
        (httpx.Response(429), None),
    ],
)
def test_product_lookup(
    monkeypatch: pytest.MonkeyPatch, response: httpx.Response, expected: str | None
) -> None:
    response.request = httpx.Request("GET", research.UPC_LOOKUP_URL)

    async def get(*_: object, **__: object) -> httpx.Response:
        return response

    monkeypatch.setattr(httpx.AsyncClient, "get", get)

    assert asyncio.run(lookup_product("012345678905")) == expected
