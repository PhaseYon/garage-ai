import asyncio
from time import monotonic
from typing import Any
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from evals.end_to_end import mocked_sales
from evals.prices import RUNS, is_fair, report
from evals.sites import mocked_site, rand_rate
from garage_ebay.models import Condition
from garage_ebay.schemas import Findings
from garage_ebay.services import claude, market, research
from garage_ebay.services.claude import SlowSearchError, decide_price, search_prices

ONE_AT_A_TIME = (
    "\nMake all 10 searches, one at a time. Wait for each answer before you start the next.\n"
)
BELT: dict[str, Any] = {
    "product_name": "HP 7QR88-67083 Belt with Pulley SVC",
    "currency": "ZAR",
    "page_price": [4400, 5300],
    "fair_price": [240, 330],
}
SEARCH_CASES: list[dict[str, Any]] = [
    {"name": "Foreign currency: a real search for the HP belt sold in South Africa", **BELT},
    {"name": "Long search: 10 real searches, one at a time", "one_at_a_time": True, **BELT},
]
CUT_OFF_CASES: list[dict[str, Any]] = [
    {
        "name": "Long search: cut off, on a box that has sales",
        "product": "Sony WH-1000XM4 headphones",
        "search": "sony wh-1000xm4",
        "seconds": 3,
        "sales": [
            ["Sony WH-1000XM4 Wireless Headphones Black NEW", 189, 6],
            ["NEW Sony WH-1000XM4 Headphones Silver", 182, 15],
            ["Sony WH-1000XM4 Bluetooth Headphones New in Box", 199, 24],
            ["Sony WH-1000XM4 Blue Brand New", 187, 33],
        ],
        "fair_price": [175, 205],
    },
]


async def search_once(case: dict[str, Any]) -> tuple[bool, float | None, str]:
    name = case["product_name"]
    item = {"product_name": name, "condition": "new", "product": name}
    low, high = case["page_price"]
    started = monotonic()
    try:
        found = await search_prices(item, [], 0)
    except SlowSearchError:
        return False, None, f"Took more than {claude.LONGEST_SEARCH} seconds."
    seconds = monotonic() - started
    exact = [x for x in found if x.is_exact and x.currency == case["currency"]]
    evidence = await market.web_prices(found, only_exact=False)
    decision = await decide_price(item, evidence, 0) if evidence else None
    listed = "; ".join(f"{c.title} ${c.total_price}" for c in evidence)
    return (
        any(low <= listing.price <= high for listing in exact),
        decision.price if decision else None,
        f"{seconds:.0f} seconds. Found: {listed or 'nothing'}. "
        f"{decision.reasoning if decision else ''}",
    )


async def check_search(case: dict[str, Any]) -> bool:
    prompt = claude.SEARCH_PROMPT + (ONE_AT_A_TIME if case.get("one_at_a_time") else "")
    with mocked_site(market.RATES, rand_rate), patch.object(claude, "SEARCH_PROMPT", prompt):
        runs = await asyncio.gather(*(search_once(case) for _ in range(RUNS)))
    results = {
        "foreign price found": all(found for found, _, _ in runs),
        "fair": all(is_fair(case, price) for _, price, _ in runs),
    }
    notes = [f"${price}. {note}" for _, price, note in runs]
    return report(case["name"], results, *notes)


async def check_cut_off_search(case: dict[str, Any]) -> bool:
    findings = Findings(product=case["product"], search=case["search"], condition=Condition.NEW)
    facts: dict[str, str | None] = {"product_name": case["product"], "condition": "new"}
    box = research.Box(Condition.NEW, facts, None, is_measured=True, findings=None)
    with (
        mocked_sales(case),
        patch.object(claude, "LONGEST_SEARCH", case["seconds"]),
        patch.object(research, "in_session", AsyncMock()),
    ):
        decision = await research.find_price(uuid4(), findings, box)
    from_the_web = [c for c in findings.comparables if c.sold_on is None]
    results = {
        "cut off": not from_the_web,
        "fair": is_fair(case, decision.price),
        "confident": decision.confident,
    }
    return report(case["name"], results, f"${decision.price}. {decision.reasoning}")
