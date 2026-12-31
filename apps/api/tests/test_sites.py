import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import Engine, text

from garage_ebay.models import Condition
from garage_ebay.schemas import Comparable
from garage_ebay.services import market
from garage_ebay.services import sites as site_limits
from garage_ebay.services.sites import Site, SiteBusyError, SiteUnavailableError
from tests.conftest import FakeSites

SOLD = "/v1/scrape"


@pytest.fixture(autouse=True)
def fresh_limits(engine: Engine) -> Iterator[None]:
    yield
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE site_limits"))


def recent_sales() -> list[Comparable]:
    return asyncio.run(market.recent_sales("sony xm4", Condition.NEW))


def test_tests_cannot_reach_a_real_site() -> None:
    site = Site("Real", "https://api.sold-comps.com", per_minute=60)

    with pytest.raises(AssertionError, match="Tests must never contact"):
        asyncio.run(site.get(SOLD))


def test_too_many_requests_pauses_the_site(sites: FakeSites) -> None:
    reset = datetime.now(UTC).replace(microsecond=0) + timedelta(hours=5)
    headers = {"X-RateLimit-Reset": str(int(reset.timestamp()))}
    sites.replies[SOLD] = [
        httpx.Response(429, json={"code": "rate_limited"}, headers=headers),
        httpx.Response(200, json={"items": []}),
    ]

    for _ in range(2):
        with pytest.raises(SiteBusyError) as busy:
            recent_sales()
        assert busy.value.until == reset
    assert len(sites.requests) == 1


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (429, {"code": "rate_limited"}, SiteBusyError),
        (429, {"code": "quota_exceeded"}, SiteUnavailableError),
        (429, {"ok": False, "error": "quota_reached"}, SiteUnavailableError),
        (401, {}, SiteUnavailableError),
        (503, {}, SiteUnavailableError),
    ],
)
def test_sold_price_site_problems(
    sites: FakeSites, status: int, body: dict[str, object], error: type[Exception]
) -> None:
    sites.replies[SOLD] = [httpx.Response(status, json=body)]

    with pytest.raises(error):
        recent_sales()


def test_recent_sales_keep_only_real_prices(sites: FakeSites) -> None:
    row = {
        "title": "Sony WH-1000XM4",
        "url": "https://www.ebay.com/itm/1?hash=abc",
        "condition": "Brand New",
        "endedAt": "2026-12-20",
        "soldPrice": "180.00",
        "soldCurrency": "USD",
        "totalPrice": "189.99",
        "bestOfferAccepted": False,
    }
    rows = [
        row,
        {**row, "totalPrice": None},
        {**row, "bestOfferAccepted": True},
        {**row, "endedAt": None},
        {**row, "soldCurrency": "CAD"},
        {**row, "url": "javascript:alert(1)"},
        {**row, "totalPrice": "0"},
    ]
    sites.replies[SOLD] = [httpx.Response(200, json={"items": rows})]

    sales = recent_sales()

    assert [str(sale.total_price) for sale in sales] == ["189.99", "180.00"]
    assert sales[0].url == "https://www.ebay.com/itm/1"
    assert sites.requests[0].headers["Authorization"] == "Bearer sold-key"


def test_older_sales_and_live_listings(sites: FakeSites) -> None:
    sold = {"title": "Sony", "url": "https://www.ebay.com/itm/1", "last_sold": "2025-01-05T10:00Z"}
    listing = {"title": "Sony", "url": "https://www.ebay.com/itm/2", "price": 99.99, "shipping": 5}
    sites.replies = {
        "/v1/sold": [
            httpx.Response(200, json={"items": [{**sold, "price": 12.1, "shipping_cost": 3.99}]})
        ],
        "/v1/active": [
            httpx.Response(
                200, json={"items": [listing, {**listing, "format": "AUCTION"}], "total_active": 7}
            )
        ],
    }

    sales = asyncio.run(market.older_sales("sony", Condition.FOR_PARTS))
    listings, total = asyncio.run(market.live_listings("sony", Condition.FOR_PARTS))

    assert [(str(s.total_price), str(s.sold_on)) for s in sales] == [("16.09", "2025-01-05")]
    assert [str(found.total_price) for found in listings] == ["104.99"]
    assert total == 7
    assert {request.url.params["condition"] for request in sites.requests} == {"parts"}


def test_every_worker_shares_one_counter(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []

    async def sleep(seconds: float) -> None:
        waits.append(seconds)
        monkeypatch.setattr(site_limits, "WINDOW", timedelta(0))

    def one_worker() -> None:
        site = Site("test", "https://example.com", per_minute=2)
        site.client = httpx.AsyncClient(
            base_url="https://example.com",
            transport=httpx.MockTransport(lambda _: httpx.Response(200)),
        )
        asyncio.run(site.get("/"))

    monkeypatch.setattr(asyncio, "sleep", sleep)
    for _ in range(3):
        one_worker()

    assert [round(wait) for wait in waits] == [61]
