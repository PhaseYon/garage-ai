import asyncio
from collections.abc import Iterator, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import Connection, Engine, select, text
from sqlalchemy.orm import Session

from evals.sites import fake_client, refuse
from garage_ebay import worker
from garage_ebay.config import get_settings
from garage_ebay.db import in_session
from garage_ebay.lambdas import pricing
from garage_ebay.models import Condition, Garage, Item, ItemStatus, Photo, ResearchState
from garage_ebay.services import claude, market, queue, research
from garage_ebay.services.claude import ResearchError, SlowSearchError
from garage_ebay.services.photos import label_keys
from garage_ebay.services.pricing import payout_before_shipping
from garage_ebay.services.research import NO_PRICE
from garage_ebay.services.shipping import Parcel
from garage_ebay.services.sites import SiteBusyError
from garage_ebay.services.storage import storage
from tests.conftest import FakeSites, add_item, jpeg, run_pricing, upload

RECENT = "/v1/scrape"
OLDER = "/v1/sold"
LIVE = "/v1/active"
ZAR_RATE = "/v2/rate/ZAR/USD"
PRINTER_TRAYS = (
    "Computers/Tablets & Networking > Printers, Scanners & Supplies > "
    "Printer & Scanner Parts & Accs > Feeders & Trays"
)

pytestmark = pytest.mark.usefixtures("aws")


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as conn:
        yield conn
        conn.rollback()
        conn.execute(text("TRUNCATE garages, site_limits, rate_limits CASCADE"))
        conn.commit()


class FakeClaude:
    def __init__(self) -> None:
        self.label = claude.Label(product="Sony WH-1000XM4", condition=Condition.NEW)
        self.photos: list[Sequence[bytes]] = []
        self.busy: list[SiteBusyError] = []
        self.facts: list[dict[str, Any]] = []
        self.listing = claude.Listing(
            product="Sony WH-1000XM4",
            search="sony wh-1000xm4",
            title="Sony WH-1000XM4 Wireless Headphones " + "Black " * 20,
            paragraphs=["Boxed <headphones>.", "Black."],
            category_path="Consumer Electronics > Portable Audio & Headphones > Headphones",
            brand="Sony",
            item_type="Headphones",
        )
        self.searched_listing: claude.Listing | None = None
        self.listing_searches: list[bool] = []
        self.parcel: Parcel | None = None
        self.measured: list[dict[str, Any]] = []
        self.fields: dict[str, str] = {}
        self.searched_fields: dict[str, str] = {}
        self.bad_rows: list[int] = []
        self.unsure = 0
        self.decisions = 0
        self.searches = 0
        self.found: list[claude.WebListing] | Exception = [belt(250)]
        self.slow_searches = 0
        self.broken_search: Exception | None = None
        self.price: claude.PriceDecision | Exception = claude.PriceDecision(
            reasoning="Three recent sales.", price=200, confident=True
        )

    async def ask(
        self,
        _: str,
        answer: type[BaseModel],
        __: str,
        facts: dict[str, Any],
        photos: Sequence[bytes] = (),
        **options: Any,
    ) -> BaseModel:
        if self.busy:
            raise self.busy.pop()
        if photos:
            self.photos.append(photos)
            return self.label
        self.facts.append(facts)
        search_web = "tools" in options
        if search_web and self.broken_search:
            raise self.broken_search
        if answer is claude.Listing:
            self.listing_searches.append(search_web)
            return (search_web and self.searched_listing) or self.listing
        if answer is claude.FilledFields:
            fields = self.searched_fields if search_web else self.fields
            filled = [claude.FilledField(name=k, value=v) for k, v in fields.items()]
            return claude.FilledFields(fields=filled)
        if answer is claude.BadMatches:
            bad = [claude.BadMatch(row=row, reason="For parts") for row in self.bad_rows]
            return claude.BadMatches(bad_matches=bad)
        if isinstance(self.price, Exception):
            raise self.price
        self.decisions += 1
        unsure = self.decisions <= self.unsure
        return self.price.model_copy(update={"confident": False} if unsure else {})

    async def search_prices(self, *_: object) -> list[claude.WebListing]:
        self.searches += 1
        if self.searches <= self.slow_searches:
            raise SlowSearchError(datetime.now(UTC))
        if isinstance(self.found, Exception):
            raise self.found
        return self.found

    async def measure_box(self, facts: dict[str, Any]) -> Parcel | None:
        self.measured.append(facts)
        return self.parcel


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    fake = FakeClaude()
    monkeypatch.setattr(claude, "ask", fake.ask)
    monkeypatch.setattr(research, "measure_box", fake.measure_box)
    monkeypatch.setattr(research, "search_prices", fake.search_prices)
    return fake


@pytest.fixture
def item(session: Session, item: Item, aws: None) -> Item:
    item.label_count = 1
    storage().write(label_keys(item)[0], jpeg())
    item.photos.append(Photo())
    session.commit()
    return item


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
    run_pricing()
    return current(client, session, item)


def research_box(client: TestClient, session: Session, item: Item) -> dict[str, Any]:
    queue.enqueue(session, item)
    return finished(client, session, item)


def test_scanning_alone_prices_the_box(
    client: TestClient, session: Session, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]
    fake.label.condition = Condition.USED

    labels = [upload(client, jpeg()) for _ in range(2)]
    item = session.get_one(Item, client.post("/items/scan", json={"labels": labels}).json()["id"])
    body = finished(client, session, item)

    assert (body["research_state"], body["status"]) == ("ready", "scanned")
    assert body["condition"] == "used"
    assert fake.facts[0] == {"product_name": "Sony WH-1000XM4", "condition": "used"}
    assert [len(photos) for photos in fake.photos] == [2]
    assert sites.paths == [RECENT]
    assert body["photos"] == []


def test_a_typed_name_prices_the_box_without_a_label(
    client: TestClient, session: Session, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]
    scanned = client.post("/items/scan", json={"product_name": " HP 653957-001 "}).json()

    body = finished(client, session, session.get_one(Item, scanned["id"]))

    assert (body["research_state"], body["status"]) == ("ready", "scanned")
    assert fake.facts[0] == {"product_name": "HP 653957-001", "condition": "new"}
    assert fake.photos == []


def test_enough_recent_sales_skip_the_second_site(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200, 20)]
    fake.bad_rows = [3]

    body = research_box(client, session, item)

    assert body["research_state"] == "ready"
    assert body["status"] == "ready"
    assert (body["market_price"], body["price"]) == ("200.00", "160.00")
    assert body["description"] == "Boxed <headphones>.\n\nBlack."
    assert body["category_id"] == "112529"
    assert (body["brand"], body["item_type"]) == ("Sony", "Headphones")
    assert len(body["title"]) <= 80
    run = body["price_runs"][0]
    assert run["reasoning"] == "Three recent sales."
    assert [c["used"] for c in run["comparables"]] == [True, True, True, False, True]
    assert run["comparables"][-1]["source"] == "Shop"
    assert (sites.paths, fake.searches) == ([RECENT], 1)


@pytest.mark.parametrize("sales", [recent(180, 190), recent(180, 190, 200, days_ago=80)])
def test_thin_sales_add_older_sales_and_live_listings(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    sales: httpx.Response,
) -> None:
    sites.replies |= {RECENT: [sales], OLDER: [older(190, 150)], LIVE: [live(250)]}

    body = research_box(client, session, item)

    assert body["research_state"] == "ready"
    assert fake.facts[-1]["live_total"] == 40
    assert [row["total_price"] for row in fake.facts[-1]["for_sale_now"]] == [
        "255.00",
        "250.00",
    ]
    prices = [c["total_price"] for c in body["price_runs"][0]["comparables"]]
    assert prices.count("190.00") == 1
    assert "150.00" in prices


@pytest.mark.parametrize(
    ("unsure", "paths", "state"),
    [
        (0, [RECENT], "ready"),
        (1, [RECENT, OLDER, LIVE], "ready"),
        (2, [RECENT, OLDER, LIVE], "low_confidence"),
    ],
)
def test_an_unsure_price_moves_on_to_the_next_source(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    unsure: int,
    paths: list[str],
    state: str,
) -> None:
    sites.replies |= {RECENT: [recent(20, 90, 300)], OLDER: [older(150)], LIVE: [live(250)]}
    fake.unsure = unsure

    body = research_box(client, session, item)

    assert (sorted(sites.paths), fake.searches) == (sorted(paths), 1)
    assert (body["research_state"], body["market_price"]) == (state, "200.00")


def belt(price: float, currency: str = "USD", *, is_exact: bool = True) -> claude.WebListing:
    return claude.WebListing(
        title="Belt",
        url=f"https://shop.com/{price}",
        source="Shop",
        price=price,
        currency=currency,
        is_exact=is_exact,
    )


def rate(dollars: float) -> httpx.Response:
    return httpx.Response(200, json={"base": "ZAR", "quote": "USD", "rate": dollars})


@pytest.mark.parametrize(
    ("found", "evidence"),
    [
        (
            [belt(49, is_exact=False), belt(5000, "ZAR"), belt(6000, "ZAR")],
            [("Belt (ZAR 5,000.00)", "250.00"), ("Belt (ZAR 6,000.00)", "300.00")],
        ),
        ([belt(49, is_exact=False)], [("Similar product: Belt", "49.00")]),
        ([belt(90), belt(70, "XXX")], [("Belt", "90.00")]),
    ],
)
def test_a_web_price_alone_prices_the_box(
    client: TestClient,
    session: Session,
    item: Item,
    fake: FakeClaude,
    sites: FakeSites,
    monkeypatch: pytest.MonkeyPatch,
    found: list[claude.WebListing],
    evidence: list[tuple[str, str]],
) -> None:
    monkeypatch.setattr(get_settings(), "soldcomps_api_key", None)
    monkeypatch.setattr(get_settings(), "compsapi_api_key", None)
    sites.replies[ZAR_RATE] = [rate(0.05)]
    fake.found = found

    body = research_box(client, session, item)

    assert (body["research_state"], body["market_price"]) == ("low_confidence", "200.00")
    shown = body["price_runs"][0]["comparables"]
    assert [(c["title"], c["total_price"]) for c in shown] == evidence
    assert [c["title"] for c in fake.facts[-1]["for_sale_now"]] == [title for title, _ in evidence]


def test_a_similar_product_is_ignored_when_the_exact_one_has_a_price(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180)]
    fake.found = [belt(49, is_exact=False)]

    body = research_box(client, session, item)

    assert [c["total_price"] for c in body["price_runs"][0]["comparables"]] == ["180.00"]


@pytest.mark.parametrize(
    "found", [ResearchError("Claude declined."), SlowSearchError(), [belt(5000, "ZAR")]]
)
def test_a_failed_web_search_never_costs_a_box_its_sales_price(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    found: list[claude.WebListing] | Exception,
) -> None:
    sites.replies |= {RECENT: [recent(180, 190, 200)], ZAR_RATE: [httpx.Response(503)]}
    fake.found = found

    body = research_box(client, session, item)

    assert (body["research_state"], body["market_price"]) == ("ready", "200.00")
    assert len(body["price_runs"][0]["comparables"]) == 3


@pytest.mark.parametrize(
    ("sales", "slow", "searches", "evidence"),
    [
        ([180, 190, 200], 1, 1, 3),
        ([180], 1, 2, 2),
        ([180], 2, 2, 1),
        ([], 1, 2, 1),
        ([], 5, 6, 1),
    ],
)
def test_a_slow_search_is_tried_again_and_never_fails_a_box(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    sales: list[int],
    slow: int,
    searches: int,
    evidence: int,
) -> None:
    sites.replies[RECENT] = [recent(*sales)]
    fake.slow_searches = slow

    body = research_box(client, session, item)

    assert (body["market_price"], body["research_error"]) == ("200.00", None)
    assert (fake.searches, len(body["price_runs"][0]["comparables"])) == (searches, evidence)


@pytest.mark.parametrize("error", [SlowSearchError(), ResearchError("Claude declined.")])
def test_a_listing_is_still_written_when_its_searches_fail(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    error: Exception,
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]
    fake.listing = fake.listing.model_copy(update={"brand": None, "category_path": PRINTER_TRAYS})
    fake.broken_search = error

    body = research_box(client, session, item)

    assert (body["research_state"], body["market_price"]) == ("ready", "200.00")
    assert (body["brand"], body["category_id"], body["item_type"]) == (None, "11197", "Headphones")
    assert body["specifics"] == {"Compatible Brand": None}


def test_a_box_that_waits_never_pays_for_the_same_search_twice(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    busy = httpx.Response(429, headers={"Retry-After": "0"})
    sites.replies |= {RECENT: [recent(180, 190, 200)], OLDER: [busy, older(150)], LIVE: [live(250)]}
    fake.unsure = 2

    body = research_box(client, session, item)

    assert body["price_runs"]
    assert sites.paths.count(OLDER) == 2
    assert fake.searches == 1


@pytest.mark.parametrize("replies", [[], [httpx.Response(503), rate(0.05)]])
def test_a_foreign_price_waits_for_the_exchange_rate(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    replies: list[httpx.Response],
) -> None:
    fake.found = [belt(5000, "ZAR")]
    if not replies:
        monkeypatch.setattr(market.RATES, "client", fake_client(refuse))
    sites.replies[ZAR_RATE] = replies

    body = research_box(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("waiting", None)
    assert body["price_runs"] == []


@pytest.mark.parametrize("found", [[], [belt(70, "XXX"), belt(49, is_exact=False)]])
def test_no_usable_price_fails(
    client: TestClient,
    session: Session,
    item: Item,
    fake: FakeClaude,
    found: list[claude.WebListing],
) -> None:
    fake.found = found

    body = research_box(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("failed", NO_PRICE)
    assert (fake.searches, fake.decisions) == (1, 0)


def test_the_listing_is_kept_when_pricing_fails(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    fake.price = ResearchError("Claude declined.")

    body = research_box(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("failed", "Claude declined.")
    assert body["title"] and body["description"] and body["category_id"]
    assert body["price_runs"] == []


def test_an_unnamed_box_asks_and_then_uses_the_answer(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    fake.label.product = None

    body = research_box(client, session, item)

    assert (body["research_state"], body["title"]) == ("needs_name", None)
    assert fake.facts == []

    sites.replies[RECENT] = [recent(180, 190, 200)]
    answer = {"product_name": "Sony XM4"}
    assert client.post(f"/items/{item.id}/research", json=answer).status_code == 202
    body = finished(client, session, item)

    assert body["research_state"] == "ready"
    assert fake.facts[0] == {
        "product_name": "Sony XM4",
        "condition": "new",
    }
    assert sites.paths == [RECENT]


def test_a_busy_site_puts_the_box_back(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [httpx.Response(429, headers={"Retry-After": "3600"})]

    body = research_box(client, session, item)

    assert body["research_state"] == "waiting"
    assert datetime.fromisoformat(body["research_at"]) > datetime.now(UTC) + timedelta(minutes=50)
    message = {"Records": [{"body": str(item.id)}]}
    pricing.handler(message, None)
    assert len(sites.requests) == 1
    assert current(client, session, item)["research_state"] == "waiting"


def test_claude_that_stays_busy_fails_after_three_tries(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    fake.busy = [SiteBusyError(datetime.now(UTC)) for _ in range(queue.MAX_TRIES)]

    body = research_box(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("failed", queue.TOO_BUSY)
    assert (fake.busy, fake.photos, sites.requests) == ([], [], [])


def test_a_label_is_only_read_once(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [
        httpx.Response(429, headers={"Retry-After": "0"}),
        recent(180, 190, 200),
    ]

    assert research_box(client, session, item)["research_state"] == "ready"
    assert len(fake.photos) == 1


@pytest.mark.parametrize("busy", [OLDER, LIVE])
def test_a_busy_second_site_keeps_the_finished_work(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    busy: str,
) -> None:
    sites.replies |= {RECENT: [recent(180, 190)], OLDER: [older(150)], LIVE: [live(250)]}
    sites.replies[busy].insert(0, httpx.Response(429, headers={"Retry-After": "0"}))

    body = research_box(client, session, item)

    assert body["research_state"] == "ready"
    assert sorted(sites.paths) == sorted([RECENT, OLDER, LIVE, busy])
    assert len([facts for facts in fake.facts if "product_name" in facts]) == 1
    assert sum(len(facts.get("listings", [])) for facts in fake.facts) == 4


def test_the_worker_starts_the_oldest_boxes_first(session: Session, garage: Garage) -> None:
    now = datetime.now(UTC)
    minutes = {"new": -1, "old": -2, "later": 1, "busy": 4, "stopped": -3}
    boxes = {
        name: add_item(
            session,
            garage,
            research_state=ResearchState.RUNNING
            if name in ("busy", "stopped")
            else ResearchState.WAITING,
            research_at=now + timedelta(minutes=minute),
        )
        for name, minute in minutes.items()
    }

    assert queue.due_boxes(session) == [boxes[name].id for name in ("stopped", "old", "new")]


def test_a_box_being_priced_is_not_priced_twice(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    queue.enqueue(session, item)

    assert queue.claim(session, item.id)
    assert not queue.claim(session, item.id)
    session.rollback()
    run_pricing()

    assert fake.photos == []


def test_a_box_that_keeps_crashing_is_marked_failed(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    queue.enqueue(session, item)
    for _ in range(queue.MAX_TRIES):
        assert queue.claim(session, item.id)
        item.research_at = datetime.now(UTC)
        session.commit()

    body = finished(client, session, item)

    assert (body["research_state"], body["research_error"]) == ("failed", queue.KEPT_STOPPING)
    assert fake.photos == []


def test_missing_credentials(client: TestClient, session: Session, item: Item) -> None:
    item.product_name = "Sony"
    session.commit()
    body = research_box(client, session, item)

    assert body["research_state"] == "failed"
    assert body["research_error"] == claude.NO_CREDENTIALS


def test_a_priced_box_cannot_be_priced_again(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    research_box(client, session, item)

    response = client.post(f"/items/{item.id}/research", json={"product_name": "Other"})

    assert response.status_code == 409


def test_owner_values_are_kept(
    client: TestClient, session: Session, item: Item, fake: FakeClaude
) -> None:
    typed = {"title": "Mine", "description": "Mine", "category_id": "1", "final_price": "20.00"}
    client.patch(f"/items/{item.id}", json=typed)

    body = research_box(client, session, item)

    assert {name: body[name] for name in typed} == typed
    assert (body["market_price"], body["price"]) == ("200.00", "20.00")


def test_item_exported_during_research_is_left_alone(
    client: TestClient,
    session: Session,
    item: Item,
    fake: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item_id = item.id

    def export(other: Session) -> None:
        other.get_one(Item, item_id).status = ItemStatus.EXPORTED
        other.commit()

    async def export_meanwhile(*_: object) -> claude.Listing:
        await in_session(export)
        return fake.listing

    monkeypatch.setattr(research, "write_listing", export_meanwhile)

    body = research_box(client, session, item)

    assert (body["status"], body["research_state"]) == ("exported", "failed")
    assert (body["title"], body["price_runs"]) == (None, [])


def test_a_box_deleted_during_research_is_forgotten(
    client: TestClient,
    session: Session,
    item: Item,
    fake: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item_id = item.id

    async def delete_meanwhile(*_: object) -> claude.Listing:
        client.post("/items/delete", json={"ids": [str(item_id)]})
        return fake.listing

    monkeypatch.setattr(research, "write_listing", delete_meanwhile)
    queue.enqueue(session, item)
    run_pricing()

    assert client.get(f"/items/{item_id}").status_code == 404
    pricing.handler({"Records": [{"body": str(item_id)}]}, None)


def test_the_local_worker_prices_boxes_without_sqs(
    client: TestClient,
    session: Session,
    item: Item,
    fake: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "queue_url", None)
    monkeypatch.setattr(worker, "IDLE_SECONDS", 0.01)
    queue.enqueue(session, item)

    async def until_priced() -> None:
        running = asyncio.create_task(worker.run_worker())
        while current(client, session, item)["research_state"] in ("waiting", "running"):
            await asyncio.sleep(0.02)
        running.cancel()

    asyncio.run(asyncio.wait_for(until_priced(), 5))

    assert current(client, session, item)["market_price"] == "200.00"


@pytest.mark.parametrize(
    ("fields", "specifics", "status"),
    [
        (
            {"Compatible Brand": "For HP", "Color": "Black", "Made up": "x"},
            {"Compatible Brand": "For HP", "Color": "Black"},
            "ready",
        ),
        ({"Color": "x" * 66}, {"Compatible Brand": None}, "scanned"),
    ],
)
def test_haiku_fills_in_the_fields_of_the_category(
    client: TestClient,
    session: Session,
    item: Item,
    sites: FakeSites,
    fake: FakeClaude,
    fields: dict[str, str],
    specifics: dict[str, str | None],
    status: str,
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]
    fake.listing.category_path = PRINTER_TRAYS
    fake.fields = fields

    body = research_box(client, session, item)

    assert body["category_id"] == "11197"
    assert fake.facts[1]["required"] == ["Compatible Brand"]
    assert (body["specifics"], body["status"]) == (specifics, status)


def test_haiku_searches_the_web_only_for_what_is_missing(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]
    found = {"brand": "HP", "category_path": PRINTER_TRAYS}
    fake.listing = fake.listing.model_copy(update=dict.fromkeys(found))
    fake.searched_listing = fake.listing.model_copy(update={**found, "item_type": None})
    fake.searched_fields = {"Compatible Brand": "For HP"}

    body = research_box(client, session, item)

    assert fake.listing_searches == [False, True]
    assert (body["brand"], body["item_type"], body["category_id"]) == ("HP", "Headphones", "11197")
    assert (body["specifics"], body["status"]) == ({"Compatible Brand": "For HP"}, "ready")


def test_a_complete_listing_needs_no_web_search(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]

    research_box(client, session, item)

    assert fake.listing_searches == [False]


def parcel(**changes: Any) -> Parcel:
    found = {"weight": 1.5, "weight_unit": "kg", "sides": [20, 30, 10], "side_unit": "cm"}
    source = {"is_packed": True, "is_exact": True, "url": "https://parts.com/1"}
    return Parcel.model_validate(found | source | changes)


def test_a_found_weight_takes_shipping_off_the_payout(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]
    fake.parcel = parcel()

    body = research_box(client, session, item)

    sides = [body[f"{side}_inches"] for side in ("length", "width", "height")]
    assert (body["weight_pounds"], sides) == ("3.40", ["11.90", "7.90", "4.00"])
    assert body["size_source"] == {"url": "https://parts.com/1", "is_exact": True}
    assert body["price"] == "160.00"
    shipping = Decimal(body["shipping_estimate"])
    assert shipping > 0
    assert Decimal(body["payout"]) == payout_before_shipping(Decimal(160)) - shipping


def test_an_owners_weight_is_never_replaced(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)]
    fake.parcel = parcel()
    client.patch(f"/items/{item.id}", json={"weight_pounds": "2.5"})

    body = research_box(client, session, item)

    assert (body["weight_pounds"], body["size_source"], fake.measured) == ("2.50", None, [])


def test_a_retry_rereads_the_label_and_leaves_the_listed_box_alone(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200), recent(180, 190, 200)]
    research_box(client, session, item)
    client.post("/items/status", json={"ids": [str(item.id)], "status": "listed"})
    before = current(client, session, item)
    fake.label.product = "Sony WH-1000XM5"
    fake.price = claude.PriceDecision(reasoning="Newer.", price=300, confident=True)

    started = client.post(f"/items/{item.id}/retry")
    busy = client.post(f"/items/{item.id}/retry")
    session.rollback()
    body = finished(client, session, item)

    assert (started.status_code, busy.status_code) == (202, 409)
    assert len(fake.photos) == 2
    retry = body["retry"]
    assert (retry["product_name"], retry["market_price"]) == ("Sony WH-1000XM5", "300.00")
    unchanged = body.keys() - {"labels", "retry"}
    assert {name: body[name] for name in unchanged} == {name: before[name] for name in unchanged}
    assert client.get(f"/items/{retry['id']}").status_code == 404
    assert [box["id"] for box in client.get("/items").json()] == [str(item.id)]
    assert client.post(f"/items/{item.id}/retry/use").status_code == 409


def send_labels(client: TestClient, item: Item, count: int = 1) -> int:
    labels = [upload(client, jpeg(50)) for _ in range(count)]
    return client.put(f"/items/{item.id}/labels", json={"labels": labels}).status_code


def test_new_labels_start_an_unnamed_box_over_and_keep_its_number(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    fake.label = claude.Label(product=None, condition=Condition.USED)
    before = research_box(client, session, item)
    fake.label = claude.Label(product="Sony WH-1000XM4", condition=Condition.NEW)
    sites.replies[RECENT] = [recent(180, 190, 200)]

    started = send_labels(client, item, 2)
    busy = send_labels(client, item)
    session.rollback()
    body = finished(client, session, item)

    assert (started, busy) == (202, 409)
    assert (before["research_state"], body["research_state"]) == ("needs_name", "ready")
    assert (body["number"], body["photos"]) == (before["number"], before["photos"])
    assert (body["price"], body["condition"], body["retry"]) == ("160.00", "new", None)
    assert [len(photos) for photos in fake.photos] == [1, 2]
    assert fake.photos[1][0] != fake.photos[0][0]


def test_new_labels_on_a_priced_box_wait_as_a_retry(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200), recent(180, 190, 200)]
    assert send_labels(client, item, 2) == 202
    session.rollback()
    before = finished(client, session, item)
    second = label_keys(item)[1]
    fake.label.product = "Sony WH-1000XM5"

    assert send_labels(client, item) == 202
    session.rollback()
    body = finished(client, session, item)

    assert (body["product_name"], body["price"]) == (before["product_name"], before["price"])
    assert body["retry"]["product_name"] == "Sony WH-1000XM5"
    assert (len(before["labels"]), len(body["labels"]), len(fake.photos[1])) == (2, 1, 1)
    with pytest.raises(ClientError, match="NoSuchKey"):
        storage().read(second)


def test_unreadable_new_labels_change_nothing(
    client: TestClient, session: Session, item: Item
) -> None:
    before = current(client, session, item)
    bad = {"labels": [upload(client, b"not an image")]}

    assert client.put(f"/items/{item.id}/labels", json=bad).status_code == 422
    assert client.put(f"/items/{item.id}/labels", json={"labels": []}).status_code == 422

    after = current(client, session, item)
    assert after | {"labels": []} == before | {"labels": []}
    assert storage().read(label_keys(item)[0]) == jpeg()


def test_using_a_retry_swaps_the_results_and_can_be_undone(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200), recent(180, 190, 200)]
    research_box(client, session, item)
    client.patch(f"/items/{item.id}", json={"final_price": "99.00"})
    fake.price = claude.PriceDecision(reasoning="Newer.", price=300, confident=True)
    client.post(f"/items/{item.id}/retry")
    before = finished(client, session, item)

    used = client.post(f"/items/{item.id}/retry/use").json()
    undone = client.post(f"/items/{item.id}/retry/use").json()

    assert (before["price"], before["retry"]["price"]) == ("99.00", "240.00")
    assert (used["price"], used["retry"]["price"]) == ("240.00", "99.00")
    assert used["price_runs"] == before["retry"]["price_runs"]
    assert (undone["price"], undone["price_runs"]) == ("99.00", before["price_runs"])


def test_deleting_a_box_deletes_its_retry_and_its_label(
    client: TestClient, session: Session, item: Item, sites: FakeSites, fake: FakeClaude
) -> None:
    sites.replies[RECENT] = [recent(180, 190, 200)] * 3
    research_box(client, session, item)
    for _ in range(2):
        client.post(f"/items/{item.id}/retry")
        assert finished(client, session, item)["retry"]["price"] == "160.00"
    [label] = label_keys(item)
    assert storage().read(label)

    assert client.post("/items/delete", json={"ids": [str(item.id)]}).status_code == 204

    assert session.scalars(select(Item)).all() == []
    with pytest.raises(ClientError, match="NoSuchKey"):
        storage().read(label)
