import asyncio
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from typing import Any

from pydantic import BaseModel

from garage_ebay.schemas import Comparable
from garage_ebay.services.claude import (
    SONNET,
    PriceDecision,
    ask,
    decide_price,
    mark_bad_matches,
)

RUNS = 5
MAX_SPREAD = 0.15
CASES = json.loads((Path(__file__).parent / "cases.json").read_text())
JUDGE_PROMPT = """
You check a price that someone else suggested for an item sold on eBay in the US. You see the
evidence they had, their price and their reasoning. The price should be what a buyer would normally
pay today, including shipping, for this product in this condition.

Reject it if the evidence doesn't support it: it is clearly too high or too low, it follows a wrong
product, a broken item or an extreme price, or it treats old sales or asking prices as if they were
recent sales. Thin evidence is fine if the reasoning admits it and the price fits what there is.
Explain the verdict in one or two sentences.
"""


class Verdict(BaseModel):
    explanation: str
    reasonable: bool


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
            }
        )
        for title, price, days, source in rows
    ]


async def judge(case: dict[str, Any], price: float | None, reasoning: str) -> Verdict:
    facts = {
        "today": date.today().isoformat(),
        "product": case["product"],
        "condition": case["condition"],
        "evidence": [
            c.model_dump(mode="json", include={"title", "total_price", "sold_on"})
            for c in comparables(case)
        ],
        "for_sale_now": case.get("live_total"),
        "price": price,
        "reasoning": reasoning,
    }
    return await ask(SONNET, Verdict, JUDGE_PROMPT, facts)


async def price_once(case: dict[str, Any]) -> tuple[list[int], PriceDecision]:
    item = {"product": case["product"], "condition": case["condition"], "owner_hint": None}
    evidence = comparables(case)
    await mark_bad_matches(item, evidence)
    skipped = [row for row, c in enumerate(evidence) if not c.used]
    return skipped, await decide_price(item, evidence, case.get("live_total"))


async def judge_catches_bad_prices() -> bool:
    case = CASES[0]
    fair = median(price for _, price, _ in case["sales"])
    verdicts = await asyncio.gather(
        *(judge(case, fair * factor, "Based on recent sales.") for factor in (0.3, 1, 3))
    )
    return [verdict.reasonable for verdict in verdicts] == [False, True, False]


async def check(case: dict[str, Any]) -> bool:
    runs = await asyncio.gather(*(price_once(case) for _ in range(RUNS)))
    prices = [decision.price for _, decision in runs if decision.price]
    middle = median(prices) if prices else 0
    spread = (max(prices) - min(prices)) / middle if prices else 0
    consistent = len(prices) in (0, RUNS) and spread <= MAX_SPREAD
    matched = all(skipped == case.get("bad_rows", []) for skipped, _ in runs)
    first = runs[0][1]
    verdict = await judge(case, first.price, first.reasoning)
    passed = consistent and matched and verdict.reasonable
    print(f"\n{'PASS' if passed else 'FAIL'}  {case['name']}")
    print(f"  Prices: {prices}, spread {spread:.0%}, bad matches found: {matched}")
    print(f"  Judge: {verdict.explanation}")
    return passed


async def main() -> None:
    if not await judge_catches_bad_prices():
        sys.exit("FAIL  The judge accepted a bad price or rejected a fair one. Fix it first.")
    print("PASS  The judge rejects bad prices")
    results = [await check(case) for case in CASES]
    print(f"\n{sum(results)} of {len(results)} cases passed.")
    sys.exit(not all(results))


if __name__ == "__main__":
    asyncio.run(main())
