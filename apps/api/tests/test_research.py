import io
import time
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import BaseModel
from sqlalchemy import Connection, Engine, text
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Item, ItemStatus, PriceRun, ResearchState
from garage_ebay.services import claude, queue, research
from garage_ebay.services.claude import ResearchError
from garage_ebay.services.research import NO_PRICE
from tests.conftest import FakeSites

LOOKUP = "/prod/trial/lookup"
RECENT = "/v1/scrape"
OLDER = "/v1/sold"
LIVE = "/v1/active"


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as conn:
        yield conn
        conn.rollback()
        conn.execute(text("TRUNCATE items, preferences CASCADE"))
        conn.commit()


class FakeClaude:
    def __init__(self) -> None:
        self.facts: list[dict[str, Any]] = []
        self.listing = claude.Listing(
            box_text="SONY WH-1000XM4",
            product="Sony WH-1000XM4",
            search="sony wh-1000xm4",
            title="Sony WH-1000XM4 Wireless Headphones " + "Black " * 20,
            paragraphs=["Boxed <headphones>.", "Black."],
            category_path="Consumer Electronics > Portable Audio & Headphones > Headphones",
        )
        self.bad_rows: list[int] = []
        self.price: claude.PriceDecision | Exception = claude.PriceDecision(
            reasoning="Three recent sales.", price=200, web_listings=[]
        )

    async def ask(
        self,
        _: str,
        answer: type[BaseModel],
        __: str,
        facts: dict[str, Any],
        *___: Any,
        **____: Any,
    ) -> BaseModel:
        self.facts.append(facts)
        if answer is claude.Listing:
            return self.listing
        if answer is claude.BadMatches:
            bad = [claude.BadMatch(row=row, reason="For parts") for row in self.bad_rows]
            return claude.BadMatches(bad_matches=bad)
        if isinstance(self.price, Exception):
            raise self.price
        return self.price


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    fake = FakeClaude()
    monkeypatch.setattr(claude, "ask", fake.ask)
    return fake


def recent(*prices: int, days_ago: int = 5) -> httpx.Response:
    rows = [
        {
            "title": "Sony WH-1000XM4",
            "url": f"https://www.ebay.com/itm/{price}",
            "endedAt": (date.today() - timedelta(days=days_ago)).isoformat(),
            "soldPrice": str(price),
            "totalPrice": str(price),
            "soldCurrency": "USD",
        }
        for price in prices
    ]
    return httpx.Response(200, json={"items": rows})


def older(*prices: int) -> httpx.Response:
    rows = [
        {
            "title": "Sony WH-1000XM4",
            "url": f"https://www.ebay.com/itm/{price}",
            "last_sold": "2025-01-05T10:00:00Z",
            "price": price,
            "shipping_cost": None,
        }
        for price in prices
    ]
    return httpx.Response(200, json={"items": rows})


def live(*prices: int) -> httpx.Response:
    rows = [
        {"title": "Sony", "url": f"https://www.ebay.com/itm/{price}", "price": price, "shipping": 5}
        for price in prices
    ]
    return httpx.Response(200, json={"items": rows, "total_active": 40})


def current(client: TestClient, session: Session, item: Item) -> dict[str, Any]:
    session.expire_all()
    body: dict[str, Any] = client.get(f"/items/{item.id}").json()
    session.rollback()
    return body


def finished(client: TestClient, session: Session, item: Item) -> dict[str, Any]:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        body = current(client, session, item)
        if body["research_state"] not in ("waiting", "running"):
            return body
        time.sleep(0.02)
    raise AssertionError(f"Still {body['research_state']}")


def add_photo(client: TestClient, item: Item) -> None:
    photo = io.BytesIO()
    Image.new("RGB", (10, 10)).save(photo, "PNG")
    response = client.post(f"/items/{item.id}/photos", files={"file": photo.getvalue()})
    assert response.status_code == 201
    assert response.json()["research_state"] in ("waiting", "running")


def upload(client: TestClient, session: Session, item: Item) -> dict[str, Any]:
    add_photo(client, item)
    return finished(client, session, item)


def test_scanning_looks_up_the_barcode_before_the_photo(
    client: TestClient, session: Session, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[LOOKUP] = [httpx.Response(200, json={"items": [{"title": "Sony XM4"}]})]
    sites.replies[RECENT] = [recent(180, 190, 200)]

    scanned = client.post("/items/scan", json={"upc": "012345678905"}).json()
    item = session.get_one(Item, scanned["id"])
    looked_up = finished(client, session, item)

    assert (looked_up["product_name"], looked_up["research_state"]) == ("Sony XM4", "pending")
    assert fake.facts == []

    body = upload(client, session, item)

    assert body["research_state"] == "ready"
    assert fake.facts[0]["product_name"] == "Sony XM4"
    assert sites.paths == [LOOKUP, RECENT]


def test_enough_recent_sales_skip_the_second_site(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200, 20)]
    fake.bad_rows = [3]

    body = upload(client, session, item)

    assert body["research_state"] == "ready"
    assert body["status"] == "awaiting_approval"
    assert (body["market_price"], body["price"]) == ("200.00", "160.00")
    assert body["description"] == "Boxed <headphones>.\n\nBlack."
    assert body["category_id"] == "112529"
    assert len(body["title"]) <= 80
    run = body["price_runs"][0]
    assert run["reasoning"] == "Three recent sales."
    assert [c["used"] for c in run["comparables"]] == [True, True, True, False]
    assert sites.paths == [LOOKUP, RECENT]


@pytest.mark.parametrize("sales", [recent(180, 190), recent(180, 190, 200, days_ago=80)])
def test_thin_sales_add_older_sales_and_live_listings(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    sales: httpx.Response,
) -> None:
    sites.replies = {RECENT: [sales], OLDER: [older(190, 150)], LIVE: [live(250)]}

    body = upload(client, session, item)

    assert body["research_state"] == "ready"
    assert fake.facts[-1]["live_total"] == 40
    assert [row["total_price"] for row in fake.facts[-1]["for_sale_now"]] == ["255.00"]
    prices = [c["total_price"] for c in body["price_runs"][0]["comparables"]]
    assert prices.count("190.00") == 1
    assert "150.00" in prices


def test_web_search_alone_is_low_confidence(
    client: TestClient,
    session: Session,
    item: Item,
    fake: FakeClaude,
    sites: FakeSites,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "soldcomps_api_key", None)
    monkeypatch.setattr(get_settings(), "compsapi_api_key", None)
    found = claude.WebListing(title="Sony", url="https://shop.com/1", source="Shop", total_price=99)
    fake.price = claude.PriceDecision(reasoning="One shop.", price=99, web_listings=[found])

    body = upload(client, session, item)

    assert (body["research_state"], body["market_price"]) == ("low_confidence", "99.00")
    assert [c["source"] for c in body["price_runs"][0]["comparables"]] == ["Shop"]
    assert sites.paths == [LOOKUP]


def test_no_price_fails_and_keeps_the_reasoning(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    fake.price = claude.PriceDecision(reasoning="Nothing similar.", price=None, web_listings=[])

    body = upload(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("failed", NO_PRICE)
    assert body["price_runs"][0]["reasoning"] == "Nothing similar."


def test_the_listing_is_kept_when_pricing_fails(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    fake.price = ResearchError("Claude declined.")

    body = upload(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("failed", "Claude declined.")
    assert body["title"] and body["description"] and body["category_id"]
    assert body["price_runs"] == []


def test_an_unnamed_box_asks_and_then_uses_the_answer(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    named, fake.listing = fake.listing, fake.listing.model_copy(update={"product": None})

    body = upload(client, session, item)

    assert (body["research_state"], body["title"]) == ("needs_name", None)

    fake.listing = named
    sites.replies[RECENT] = [recent(180, 190, 200)]
    answer = {"product_name": "Sony XM4", "hint": "Black"}
    assert client.post(f"/items/{item.id}/research", json=answer).status_code == 202
    body = finished(client, session, item)

    assert body["research_state"] == "ready"
    assert body["price_runs"][0]["hint"] == "Black"
    assert fake.facts[1] == {
        "product_name": "Sony XM4",
        "condition": "new",
        "owner_hint": "Black",
    }
    assert sites.paths == [LOOKUP, RECENT]


def test_another_photo_tries_an_unnamed_box_again(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    named, fake.listing = fake.listing, fake.listing.model_copy(update={"product": None})
    assert upload(client, session, item)["research_state"] == "needs_name"

    fake.listing = named

    assert upload(client, session, item)["title"]


def test_a_busy_site_puts_the_box_back(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[LOOKUP] = [httpx.Response(429, headers={"Retry-After": "3600"})]

    add_photo(client, item)
    deadline = time.monotonic() + 5
    while not sites.requests or current(client, session, item)["research_state"] != "waiting":
        assert time.monotonic() < deadline
        time.sleep(0.02)

    body = current(client, session, item)
    assert datetime.fromisoformat(body["research_at"]) > datetime.now(UTC) + timedelta(minutes=50)
    assert fake.facts == []


def test_a_site_that_stays_busy_fails_after_three_tries(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[LOOKUP] = [httpx.Response(429, headers={"Retry-After": "0"}) for _ in range(3)]

    body = upload(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("failed", queue.TOO_BUSY)
    assert len(sites.requests) == queue.MAX_TRIES


@pytest.mark.parametrize("busy", [OLDER, LIVE])
def test_a_busy_second_site_keeps_the_finished_work(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    busy: str,
) -> None:
    sites.replies = {RECENT: [recent(180, 190)], OLDER: [older(150)], LIVE: [live(250)]}
    sites.replies[busy].insert(0, httpx.Response(429, headers={"Retry-After": "0"}))

    body = upload(client, session, item)

    assert body["research_state"] == "ready"
    assert sorted(sites.paths) == sorted([LOOKUP, RECENT, OLDER, LIVE, busy])
    assert len([facts for facts in fake.facts if "product_name" in facts]) == 1
    assert sum(len(facts.get("listings", [])) for facts in fake.facts) == 4


def test_a_failed_price_is_retried_without_new_lookups_unless_the_hint_changes(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200), recent(180, 190, 200)]
    price, fake.price = fake.price, ResearchError("Claude is down.")
    assert upload(client, session, item)["research_state"] == "failed"

    fake.price = price
    client.post(f"/items/{item.id}/research", json={})
    assert finished(client, session, item)["research_state"] == "ready"
    assert sites.paths == [LOOKUP, RECENT]

    client.post(f"/items/{item.id}/research", json={"hint": "Black"})
    assert finished(client, session, item)["research_state"] == "ready"
    assert sites.paths == [LOOKUP, RECENT, RECENT]


def test_the_oldest_waiting_box_goes_first(session: Session) -> None:
    now = datetime.now(UTC)
    times = {"new": now - timedelta(1), "old": now - timedelta(2), "later": now + timedelta(1)}
    boxes = {
        name: Item(upc="012345678905", research_state=ResearchState.WAITING, research_at=at)
        for name, at in times.items()
    }
    session.add_all(boxes.values())
    session.commit()

    claimed = [queue.claim_next(session) for _ in range(3)]

    assert claimed == [boxes["old"].id, boxes["new"].id, None]


def test_missing_credentials(client: TestClient, session: Session, item: Item) -> None:
    body = upload(client, session, item)

    assert body["research_state"] == "failed"
    assert body["research_error"] == claude.NO_CREDENTIALS


def test_research_is_refused_when_not_allowed(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    def refusal() -> str:
        response = client.post(f"/items/{item.id}/research", json={})
        assert response.status_code == 409
        return str(response.json()["detail"])

    assert "photo" in refusal()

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

    body = upload(client, session, item)

    assert {name: body[name] for name in typed} == typed
    assert (body["market_price"], body["price"]) == ("200.00", "20.00")


def test_item_exported_during_research_is_left_alone(
    client: TestClient,
    session: Session,
    item: Item,
    fake: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def export_meanwhile(*_: object) -> claude.Listing:
        item.status = ItemStatus.EXPORTED
        session.commit()
        return fake.listing

    monkeypatch.setattr(research, "write_listing", export_meanwhile)

    body = upload(client, session, item)

    assert (body["status"], body["research_state"]) == ("exported", "failed")
    assert (body["title"], body["price_runs"]) == (None, [])


def test_interrupted_research_starts_again(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    upload(client, session, item)
    item.research_state = ResearchState.RUNNING
    session.commit()

    with TestClient(client.app):
        body = finished(client, session, item)

    assert len(body["price_runs"]) == 2
