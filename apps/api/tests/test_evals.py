import asyncio
from typing import Any

import pytest
from pydantic import BaseModel

from evals import prices
from garage_ebay.services import claude


def test_the_price_eval_runs_every_case(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def ask(_: str, answer: type[BaseModel], __: str, facts: Any, **___: Any) -> BaseModel:
        if answer is claude.BadMatches:
            case = next(c for c in prices.CASES if c["product"] == facts["item"]["product"])
            bad = [claude.BadMatch(row=row, reason="Bad") for row in case.get("bad_rows", [])]
            return claude.BadMatches(bad_matches=bad)
        if answer is claude.PriceDecision:
            return claude.PriceDecision(reasoning="Fair.", price=100, web_listings=[])
        return prices.Verdict(explanation="Fine.", reasonable=90 < facts["price"] < 300)

    monkeypatch.setattr(claude, "ask", ask)
    monkeypatch.setattr(prices, "ask", ask)

    with pytest.raises(SystemExit) as finished:
        asyncio.run(prices.main())

    assert finished.value.code == 0
    assert f"{len(prices.CASES)} of {len(prices.CASES)} cases passed" in capsys.readouterr().out
