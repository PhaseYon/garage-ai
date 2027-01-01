from collections.abc import Iterable, Sequence
from contextlib import suppress
from typing import Any

from pydantic import ValidationError

from garage_ebay.config import get_settings
from garage_ebay.models import Condition
from garage_ebay.schemas import Comparable
from garage_ebay.services.claude import WebListing
from garage_ebay.services.sites import Site, SiteBusyError, SiteError, SiteUnavailableError

SOLDCOMPS = Site("SoldComps", "https://api.sold-comps.com", per_minute=60)
COMPSAPI = Site("CompsAPI", "https://api.compsapi.com", per_minute=10)
RATES = Site("Frankfurter", "https://api.frankfurter.dev", per_minute=60)

RECENT_COUNT = 120
OLDER_COUNT = 50
OLDER_DAYS = 1095
LIVE_COUNT = 50
SOLDCOMPS_CONDITIONS = {Condition.NEW: "new", Condition.USED: "used"}
COMPSAPI_CONDITIONS = {Condition.FOR_PARTS: "parts"}


class RatesDownError(SiteBusyError):
    pass


async def recent_sales(search: str, condition: Condition) -> list[Comparable]:
    body = await SOLDCOMPS.get_json(
        "/v1/scrape",
        {"Authorization": f"Bearer {_key(get_settings().soldcomps_api_key)}"},
        keyword=search,
        count=RECENT_COUNT,
        ebaySite="ebay.com",
        itemCondition=SOLDCOMPS_CONDITIONS.get(condition, "any"),
    )
    return to_comparables(
        {
            "title": row.get("title"),
            "url": _item_url(row),
            "source": SOLDCOMPS.name,
            "total_price": row.get("totalPrice") or row.get("soldPrice"),
            "sold_on": row.get("endedAt"),
            "condition": row.get("condition"),
        }
        for row in body.get("items", [])
        if row.get("soldCurrency") == "USD"
        and row.get("endedAt")
        and not row.get("bestOfferAccepted")
        and not row.get("soldPriceMax")
    )


async def older_sales(search: str, condition: Condition) -> list[Comparable]:
    body = await _compsapi(
        "/v1/sold", search, condition, days=OLDER_DAYS, size=OLDER_COUNT, site="US"
    )
    return to_comparables(
        {
            "title": row.get("title"),
            "url": _item_url(row),
            "source": COMPSAPI.name,
            "total_price": (row.get("price") or 0) + (row.get("shipping_cost") or 0),
            "sold_on": row["last_sold"][:10],
            "condition": row.get("condition") or condition,
        }
        for row in body.get("items", [])
        if row.get("last_sold")
    )


async def live_listings(search: str, condition: Condition) -> tuple[list[Comparable], int]:
    body = await _compsapi("/v1/active", search, condition, per_page=LIVE_COUNT, site="US")
    listings = to_comparables(
        {
            "title": row.get("title"),
            "url": _item_url(row),
            "source": "For sale now on eBay",
            "total_price": (row.get("price") or 0) + (row.get("shipping") or 0),
            "condition": row.get("condition"),
        }
        for row in body.get("items", [])
        if row.get("format") != "AUCTION"
    )
    return listings, body.get("total_active") or len(listings)


async def web_prices(listings: Sequence[WebListing], *, only_exact: bool) -> list[Comparable]:
    exact = [listing for listing in listings if listing.is_exact]
    if exact or only_exact:
        return await _in_dollars(exact)
    similar = await _in_dollars(listings)
    for comparable in similar:
        comparable.title = f"Similar product: {comparable.title}"
    return similar


async def _in_dollars(listings: Sequence[WebListing]) -> list[Comparable]:
    rates = {currency: await _dollar_rate(currency) for currency in {x.currency for x in listings}}
    return to_comparables(
        {
            "title": listing.title
            if listing.currency == "USD"
            else f"{listing.title} ({listing.currency} {listing.price:,.2f})",
            "url": listing.url,
            "source": listing.source,
            "total_price": listing.price * rates[listing.currency],
            "condition": listing.condition,
        }
        for listing in listings
    )


async def _dollar_rate(currency: str) -> float:
    if currency == "USD":
        return 1
    try:
        response = await RATES.get(f"/v2/rate/{currency}/USD")
    except SiteError as error:
        raise RatesDownError(error.until) from error
    if response.is_server_error:
        raise RatesDownError
    return float(response.json()["rate"]) if response.is_success else 0


async def _compsapi(path: str, search: str, condition: Condition, **params: str | int) -> Any:
    headers = {"X-API-Key": _key(get_settings().compsapi_api_key)}
    params["condition"] = COMPSAPI_CONDITIONS.get(condition, condition.value)
    return await COMPSAPI.get_json(path, headers, q=search, **params)


def _item_url(row: dict[str, Any]) -> str:
    return str(row.get("url")).partition("?")[0]


def _key(value: str | None) -> str:
    if not value:
        raise SiteUnavailableError
    return value


def to_comparables(rows: Iterable[dict[str, Any]]) -> list[Comparable]:
    found = []
    for row in rows:
        with suppress(ValidationError):
            found.append(Comparable.model_validate(row))
    return found
