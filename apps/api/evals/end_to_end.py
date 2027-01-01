from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from typing import Any
from unittest.mock import patch

import httpx

from evals.fields import fill_in
from evals.judge import LISTING_PROMPT, ListingVerdict
from evals.prices import is_fair, price_once, report
from garage_ebay.config import get_settings
from garage_ebay.models import Condition
from garage_ebay.services import claude, market, sites
from garage_ebay.services.categories import match_category
from garage_ebay.services.research import complete_listing


def refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(f"Evals never call {request.url.host}")


for site in (market.SOLDCOMPS, market.COMPSAPI):
    site.client = httpx.AsyncClient(
        base_url="https://mock.test", transport=httpx.MockTransport(refuse)
    )


@contextmanager
def mocked_sales(case: dict[str, Any]) -> Iterator[None]:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/scrape":
            words = request.url.params["keyword"].lower().split()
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
        patch.object(market.SOLDCOMPS, "client", mock),
        patch.object(get_settings(), "soldcomps_api_key", "mock"),
        patch.object(sites, "take_turn", lambda *_: 0),
    ):
        yield


async def check_end_to_end(case: dict[str, Any]) -> bool:
    expected = case["end_to_end"]
    facts = {"product_name": expected["product_name"], "condition": case["condition"]}
    listing, category_id = await complete_listing(facts)
    filled = await fill_in(listing, category_id)
    right_category = match_category(expected["category"])
    with mocked_sales(case):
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
        "category": right_category is not None and category_id == right_category.id,
        "required fields": all(filled.values()),
        "price": is_fair(case, decision.price),
    }
    return report(
        f"End to end: {case['product']}",
        results,
        f"Product: {facts['product_name']}",
        f"Search: {listing.search} ({len(evidence)} sales found)",
        f"Title: {listing.title}",
        f"Category: {listing.category_path}",
        f"Filled in: {filled}",
        f"Price: {decision.price}",
        f"Judge: {verdict.explanation}",
    )
