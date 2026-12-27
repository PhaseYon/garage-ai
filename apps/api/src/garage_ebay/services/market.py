from collections.abc import Iterable
from typing import Any

import httpx
from pydantic import ValidationError

from garage_ebay.config import get_settings
from garage_ebay.models import Condition
from garage_ebay.schemas import Comparable
from garage_ebay.services.pricing import to_cents
from garage_ebay.services.sites import Site, SiteBusyError, SiteUnavailableError

UPCITEMDB = Site("UPCitemdb", "https://api.upcitemdb.com", per_minute=6, at_once=1)
SOLDCOMPS = Site("SoldComps", "https://api.sold-comps.com", per_minute=60, at_once=8)
COMPSAPI = Site("CompsAPI", "https://api.compsapi.com", per_minute=10, at_once=8)

RECENT_COUNT = 120
OLDER_COUNT = 50
OLDER_DAYS = 1095
LIVE_COUNT = 50
SOLDCOMPS_CONDITIONS = {Condition.NEW: "new", Condition.USED: "used"}
COMPSAPI_CONDITIONS = {Condition.FOR_PARTS: "parts"}


async def lookup_product(upc: str) -> str | None:
    try:
        response = await UPCITEMDB.get("/prod/trial/lookup", upc=upc)
    except SiteUnavailableError as error:
        raise SiteBusyError from error
    if response.status_code in (httpx.codes.NOT_FOUND, httpx.codes.BAD_REQUEST):
        return None
    try:
        items = response.raise_for_status().json()["items"]
        return str(items[0]["title"]).strip() or None if items else None
    except (httpx.HTTPStatusError, ValueError, LookupError, TypeError) as error:
        raise SiteBusyError from error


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
        try:
            comparable = Comparable.model_validate(row)
        except ValidationError:
            continue
        comparable.total_price = to_cents(comparable.total_price)
        found.append(comparable)
    return found
