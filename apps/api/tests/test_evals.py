import asyncio
from collections import Counter
from typing import Any

import pytest
from pydantic import BaseModel

from evals import __main__ as evals
from evals import judge, prices
from garage_ebay.services import claude
from garage_ebay.services.categories import match_category

LISTINGS = [case["listing"] for case in evals.CASES if "listing" in case]


class FakeClaude:
    def __init__(self) -> None:
        self.calls: Counter[type[BaseModel]] = Counter()
        self.price_factor = 1.0
        self.judge_is_strict = True
        self.category = ""

    async def ask(
        self, _: str, answer: type[BaseModel], __: str, facts: Any, *___: Any, **options: Any
    ) -> BaseModel:
        self.calls[answer] += 1
        assert "tools" not in options
        if answer is judge.ReasoningVerdict:
            unsound = self.judge_is_strict and facts["reasoning"] == prices.UNSOUND
            return judge.ReasoningVerdict(explanation="Fine.", sound=not unsound)
        if answer is judge.ListingVerdict:
            return judge.ListingVerdict(
                explanation="Fine.", title_accurate=True, description_accurate=True
            )
        if answer is claude.Listing:
            wanted = next(x for x in LISTINGS if x["barcode_name"] == facts["product_name"])
            product = next(c["product"] for c in evals.CASES if c.get("listing") == wanted)
            return claude.Listing(
                box_text=wanted["photo_text"],
                product=product,
                search=product,
                title=wanted["title"],
                paragraphs=[wanted["description"]],
                category_path=self.category or wanted["category"],
            )
        case = next(c for c in evals.CASES if c["product"] == facts["item"]["product"])
        if answer is claude.BadMatches:
            bad = [claude.BadMatch(row=row, reason="Bad") for row in case.get("bad_rows", [])]
            return claude.BadMatches(bad_matches=bad)
        price = sum(case["fair_price"]) / 2 * self.price_factor
        return claude.PriceDecision(reasoning="Fair.", price=price, web_listings=[])


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    fake = FakeClaude()
    monkeypatch.setattr(claude, "ask", fake.ask)
    return fake


def run_evals() -> object:
    with pytest.raises(SystemExit) as finished:
        asyncio.run(evals.main())
    return finished.value.code


def test_good_answers_pass(fake: FakeClaude) -> None:
    assert run_evals() == 0
    assert fake.calls.total() == 91


def test_consistently_wrong_prices_fail(
    fake: FakeClaude, capsys: pytest.CaptureFixture[str]
) -> None:
    fake.price_factor = 3

    assert run_evals() == 1
    assert "0 of 10 checks passed" in capsys.readouterr().out


def test_a_wrong_category_fails_only_the_listings(
    fake: FakeClaude, capsys: pytest.CaptureFixture[str]
) -> None:
    fake.category = "Books & Magazines > Books"

    assert run_evals() == 1
    assert "7 of 10 checks passed" in capsys.readouterr().out


def test_a_judge_that_accepts_anything_stops_the_run(fake: FakeClaude) -> None:
    fake.judge_is_strict = False

    assert "judge" in str(run_evals())
    assert fake.calls.total() == 2


@pytest.mark.parametrize(
    ("answers", "consistent"),
    [([100, 105, 110], True), ([100, 105, 130], False), ([100, None, 100], False)],
)
def test_consistent_prices(answers: list[float | None], consistent: bool) -> None:
    assert prices.is_consistent(answers) == consistent


def test_the_example_listings_are_valid() -> None:
    for listing in LISTINGS:
        assert len(listing["title"]) <= 80
        assert match_category(listing["category"])
