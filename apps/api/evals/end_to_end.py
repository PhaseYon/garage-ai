from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from typing import Any
from unittest.mock import patch

import httpx

from evals.judge import LISTING_PROMPT, ListingVerdict
from evals.prices import is_fair, price_once, report
from garage_ebay.config import get_settings
from garage_ebay.models import Condition
from garage_ebay.services import claude, market
from garage_ebay.services.categories import match_category
from garage_ebay.services.claude import write_listing


@contextmanager
def mocked_sites(case: dict[str, Any]) -> Iterator[None]:
    expected = case["end_to_end"]

    def answer(request: httpx.Request) -> httpx.Response:
        asked = request.url.params
        if request.url.path == "/prod/trial/lookup" and asked["upc"] == expected["upc"]:
            return httpx.Response(200, json={"items": [{"title": expected["barcode_name"]}]})
        if request.url.path == "/v1/scrape":
            words = asked["keyword"].lower().split()
            sales = [
                {
                    "title": title,
                    "url": f"https://www.ebay.com/itm/{row}",
                    "totalPrice": price,
                    "soldCurrency": "USD",
                    "endedAt": (date.today() - timedelta(days=days)).isoformat(),
                }
                for row, (title, price, days) in enumerate(case["sales"])
                if all(word in title.lower() for word in words)
            ]
            return httpx.Response(200, json={"items": sales})
        return httpx.Response(404, json={})

    mock = httpx.AsyncClient(base_url="https://mock.test", transport=httpx.MockTransport(answer))
    with (
        patch.object(market.UPCITEMDB, "client", mock),
        patch.object(market.SOLDCOMPS, "client", mock),
        patch.object(get_settings(), "soldcomps_api_key", "mock"),
    ):
        yield


async def check_end_to_end(case: dict[str, Any]) -> bool:
    expected = case["end_to_end"]
    with mocked_sites(case):
        facts = {
            "product_name": await market.lookup_product(expected["upc"]),
            "condition": case["condition"],
            "owner_hint": None,
        }
        listing = await write_listing([], facts)
        evidence = await market.recent_sales(listing.search or "", Condition(case["condition"]))
    comparison = {
        "facts": facts,
        "example": {"title": expected["title"], "description": expected["description"]},
        "written": {"title": listing.title, "description": listing.paragraphs},
    }
    verdict = await claude.ask(claude.SONNET, ListingVerdict, LISTING_PROMPT, comparison)
    decision = await price_once({**facts, "product": listing.product}, evidence)
    results = {
        "title": verdict.title_accurate and len(listing.title) <= 80,
        "description": verdict.description_accurate,
        "category": match_category(listing.category_path or "")
        == match_category(expected["category"]),
        "price": is_fair(case, decision.price),
    }
    return report(
        f"End to end: {case['product']}",
        results,
        f"Barcode: {expected['upc']} is {facts['product_name']}",
        f"Search: {listing.search} ({len(evidence)} sales found)",
        f"Title: {listing.title}",
        f"Category: {listing.category_path}",
        f"Price: {decision.price}",
        f"Judge: {verdict.explanation}",
    )
