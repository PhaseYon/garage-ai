import asyncio
from collections.abc import Sequence
from datetime import date, timedelta
from statistics import median
from typing import Any

from evals.judge import REASONING_PROMPT, ReasoningVerdict
from evals.sites import mocked_site, rand_rate
from garage_ebay.schemas import Comparable
from garage_ebay.services import claude, market
from garage_ebay.services.claude import (
    PriceDecision,
    WebListing,
    decide_price,
    mark_bad_matches,
)

RUNS = 3
MAX_SPREAD = 0.15
SOUND = "Five recent sales of the same new model, from $182 to $199, support a price near $189."
UNSOUND = "Hundreds of sales this week at exactly $189 make this price certain."


def comparables(case: dict[str, Any]) -> list[Comparable]:
    rows = [(*sale, "Sold") for sale in case["sales"]]
    rows += [(*listing, None, "For sale") for listing in case.get("live", [])]
    return [
        Comparable.model_validate(
            {
                "title": title,
                "url": "https://example.com",
                "source": source,
                "total_price": price,
                "sold_on": days and date.today() - timedelta(days=days),
                "condition": case["condition"],
            }
        )
        for title, price, days, source in rows
    ]


async def price_once(
    item: dict[str, str | None],
    evidence: list[Comparable],
    live_total: int | None = None,
    web: Sequence[WebListing] = (),
) -> PriceDecision:
    await mark_bad_matches(item, evidence)
    evidence += await market.web_prices(web, only_exact=any(c.used for c in evidence))
    return await decide_price(item, evidence, live_total)


def is_fair(case: dict[str, Any], price: float | None) -> bool:
    low, high = case["fair_price"]
    return price is not None and low <= price <= high


def is_consistent(prices: Sequence[float | None]) -> bool:
    found = [price for price in prices if price]
    return len(found) == len(prices) and max(found) - min(found) <= MAX_SPREAD * median(found)


async def judge(
    case: dict[str, Any], evidence: list[Comparable], price: float | None, reasoning: str
) -> ReasoningVerdict:
    facts = {
        "today": date.today().isoformat(),
        "product": case["product"],
        "condition": case["condition"],
        "evidence": [
            c.model_dump(
                mode="json", include={"title", "source", "total_price", "sold_on", "condition"}
            )
            for c in evidence
            if c.used
        ],
        "for_sale_now": case.get("live_total"),
        "price": price,
        "reasoning": reasoning,
    }
    return await claude.ask(claude.SONNET, ReasoningVerdict, REASONING_PROMPT, facts)


async def judge_works(case: dict[str, Any]) -> bool:
    evidence = comparables(case)
    verdicts = await asyncio.gather(
        *(judge(case, evidence, 189, reasoning) for reasoning in (SOUND, UNSOUND))
    )
    return [verdict.sound for verdict in verdicts] == [True, False]


async def check_price(case: dict[str, Any]) -> bool:
    item = {"product": case["product"], "condition": case["condition"]}
    evidence = [comparables(case) for _ in range(RUNS)]
    web = [WebListing(**listing) for listing in case.get("web", [])]
    with mocked_site(market.RATES, rand_rate):
        decisions = await asyncio.gather(
            *(price_once(item, found, case.get("live_total"), web) for found in evidence)
        )
    prices = [decision.price for decision in decisions]
    verdict = await judge(case, evidence[0], prices[0], decisions[0].reasoning)
    results = {
        "matches": all(
            [row for row, c in enumerate(found) if not c.used] == case.get("bad_rows", [])
            for found in evidence
        ),
        "consistent": case.get("confident") is False or is_consistent(prices),
        "fair": all(is_fair(case, price) for price in prices),
        "reasoning": verdict.sound,
        "confidence": all(
            decision.confident == case.get("confident", decision.confident)
            for decision in decisions
        ),
    }
    return report(case["name"], results, f"Prices: {prices}", f"Judge: {verdict.explanation}")


def report(name: str, results: dict[str, bool], *notes: str) -> bool:
    passed = all(results.values())
    print(f"\n{'PASS' if passed else 'FAIL'}  {name}")
    print("  " + ", ".join(f"{part}: {'ok' if ok else 'WRONG'}" for part, ok in results.items()))
    for note in notes:
        print(f"  {note}")
    return passed
