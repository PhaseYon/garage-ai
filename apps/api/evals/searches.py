import asyncio
from typing import Any

from evals.prices import RUNS, is_fair, report
from evals.sites import mocked_site, rand_rate
from garage_ebay.services import market
from garage_ebay.services.claude import decide_price, search_prices

SEARCH_CASES: list[dict[str, Any]] = [
    {
        "name": "Foreign currency: a real search for the HP belt sold in South Africa",
        "product_name": "HP 7QR88-67083 Belt with Pulley SVC",
        "currency": "ZAR",
        "page_price": [4400, 5300],
        "fair_price": [240, 330],
    },
]


async def search_once(case: dict[str, Any]) -> tuple[bool, float | None, str]:
    name = case["product_name"]
    item = {"product_name": name, "condition": "new", "product": name}
    low, high = case["page_price"]
    found = await search_prices(item, [], 0)
    exact = [x for x in found if x.is_exact and x.currency == case["currency"]]
    evidence = await market.web_prices(found, only_exact=False)
    decision = await decide_price(item, evidence, 0) if evidence else None
    listed = "; ".join(f"{c.title} ${c.total_price}" for c in evidence)
    return (
        any(low <= listing.price <= high for listing in exact),
        decision.price if decision else None,
        f"Found: {listed or 'nothing'}. {decision.reasoning if decision else ''}",
    )


async def check_search(case: dict[str, Any]) -> bool:
    with mocked_site(market.RATES, rand_rate):
        runs = await asyncio.gather(*(search_once(case) for _ in range(RUNS)))
    results = {
        "foreign price found": all(found for found, _, _ in runs),
        "fair": all(is_fair(case, price) for _, price, _ in runs),
    }
    notes = [f"${price}. {note}" for _, price, note in runs]
    return report(case["name"], results, *notes)
