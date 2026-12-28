import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from garage_ebay.models import Condition
from garage_ebay.schemas import Comparable
from garage_ebay.services import market
from garage_ebay.services.sites import Site, SiteBusyError, SiteUnavailableError
from tests.conftest import FakeSites

LOOKUP = "/prod/trial/lookup"
SOLD = "/v1/scrape"


def recent_sales() -> list[Comparable]:
    return asyncio.run(market.recent_sales("sony xm4", Condition.NEW))


def test_tests_cannot_reach_a_real_site() -> None:
    site = Site("Real", "https://api.sold-comps.com", per_minute=60, at_once=8)

    with pytest.raises(AssertionError, match="Tests must never contact"):
        asyncio.run(site.get(SOLD))


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(200, json={"items": [{"title": "Sony WH-1000XM4"}]}), "Sony WH-1000XM4"),
        (httpx.Response(200, json={"items": []}), None),
        (httpx.Response(404, json={"code": "NOT_FOUND"}), None),
        (httpx.Response(400, json={"code": "INVALID_UPC"}), None),
    ],
)
def test_product_lookup(sites: FakeSites, response: httpx.Response, expected: str | None) -> None:
    sites.replies[LOOKUP] = [response]

    assert asyncio.run(market.lookup_product("012345678905")) == expected


def test_too_many_requests_is_not_an_unknown_product(sites: FakeSites) -> None:
    reset = datetime.now(UTC).replace(microsecond=0) + timedelta(hours=5)
    headers = {"X-RateLimit-Reset": str(int(reset.timestamp()))}
    sites.replies[LOOKUP] = [
        httpx.Response(429, json={"code": "EXCEED_LIMIT"}, headers=headers),
        httpx.Response(200, json={"items": [{"title": "Never asked"}]}),
    ]

    for _ in range(2):
        with pytest.raises(SiteBusyError) as busy:
            asyncio.run(market.lookup_product("012345678905"))
        assert busy.value.until == reset
    assert len(sites.requests) == 1


@pytest.mark.parametrize("response", [httpx.Response(503), httpx.Response(200, text="oops")])
def test_a_broken_lookup_is_tried_again(sites: FakeSites, response: httpx.Response) -> None:
    sites.replies[LOOKUP] = [response]

    with pytest.raises(SiteBusyError):
        asyncio.run(market.lookup_product("012345678905"))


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


def test_the_counter_waits_instead_of_sending_too_many(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    sent: list[float] = []

    async def sleep(seconds: float) -> None:
        clock[0] += seconds

    def answer(_: httpx.Request) -> httpx.Response:
        sent.append(clock[0])
        return httpx.Response(200)

    fake_time = SimpleNamespace(monotonic=lambda: clock[0])
    monkeypatch.setattr("garage_ebay.services.sites.time", fake_time)
    monkeypatch.setattr("garage_ebay.services.sites.asyncio.sleep", sleep)
    site = Site("test", "https://example.com", per_minute=2, at_once=1)
    site.client = httpx.AsyncClient(
        base_url="https://example.com", transport=httpx.MockTransport(answer)
    )

    async def send_five() -> None:
        await asyncio.gather(*(site.get("/") for _ in range(5)))

    asyncio.run(send_five())

    assert sent == [1000, 1000, 1061, 1061, 1122]
