import asyncio
from collections import Counter
from typing import Any

import pytest
from pydantic import BaseModel

from evals import __main__ as evals
from evals import fields, judge, labels, prices, searches, sizes
from garage_ebay.models import Condition
from garage_ebay.services import claude, research
from garage_ebay.services.categories import load_categories, match_category
from garage_ebay.services.shipping import Parcel

END_TO_END = evals.CASES[0]["end_to_end"]
LABEL_PRODUCT = "HP 653957-001 600GB"
HARD_DRIVES = (
    "Computers/Tablets & Networking > Drives, Storage & Blank Media > "
    "Hard Drives (HDD, SSD & NAS) > Internal Hard Disk Drives"
)


class FakeClaude:
    def __init__(self) -> None:
        self.calls: Counter[type[BaseModel]] = Counter()
        self.price_factor = 1.0
        self.judge_is_strict = True
        self.category = END_TO_END["category"]
        self.search = "sony wh-1000xm4"
        self.label_title = LABEL_PRODUCT
        self.toner_pounds = 2.35
        self.skipped = 0

    async def ask(
        self, _: str, answer: type[BaseModel], __: str, facts: Any, *___: Any, **options: Any
    ) -> BaseModel:
        self.calls[answer] += 1
        if answer is claude.Label:
            return claude.Label(product=LABEL_PRODUCT, condition=Condition.NEW)
        assert "tools" not in options or answer is claude.FilledFields
        if answer is judge.ReasoningVerdict:
            unsound = self.judge_is_strict and facts["reasoning"] == prices.UNSOUND
            return judge.ReasoningVerdict(explanation="Fine.", sound=not unsound)
        if answer is judge.ListingVerdict:
            return judge.ListingVerdict(
                explanation="Fine.", title_accurate=True, description_accurate=True
            )
        if answer is claude.FilledFields:
            answers = {c["product_name"]: c["fields"] for c in fields.FIELD_CASES}
            values = answers.get(facts["item"]["title"], {"Storage Capacity": "600 GB"})
            filled = [claude.FilledField(name=k, value=v) for k, v in values.items() if v]
            return claude.FilledFields(fields=filled)
        if answer is claude.Listing:
            by_name = {c["product_name"]: c for c in fields.FIELD_CASES}
            if known := by_name.get(facts["product_name"]):
                return claude.Listing(
                    product=facts["product_name"],
                    search="",
                    title=facts["product_name"],
                    paragraphs=[],
                    category_path=load_categories()[known["category_id"]].path,
                    brand="HP",
                    item_type="Part",
                )
            if facts["product_name"] == LABEL_PRODUCT:
                return claude.Listing(
                    product=LABEL_PRODUCT,
                    search=LABEL_PRODUCT,
                    title=self.label_title,
                    paragraphs=["A hard drive."],
                    category_path=HARD_DRIVES,
                    brand="HP",
                    item_type="Internal Hard Drive",
                )
            assert facts["product_name"] == END_TO_END["product_name"]
            return claude.Listing(
                product=evals.CASES[0]["product"],
                search=self.search,
                title=END_TO_END["title"],
                paragraphs=[END_TO_END["description"]],
                category_path=self.category,
                brand="Sony",
                item_type="Headphones",
            )
        cases = [*evals.CASES, {"product": LABEL_PRODUCT, **labels.SALES}]
        case = next(c for c in cases if c["product"] == facts["item"]["product"])
        if answer is claude.BadMatches:
            bad = [claude.BadMatch(row=row, reason="Bad") for row in case.get("bad_rows", [])]
            return claude.BadMatches(bad_matches=bad)
        price = sum(case["fair_price"]) / 2 * self.price_factor
        return claude.PriceDecision(
            reasoning="Fair.",
            price=price,
            confident=case.get("confident", True),
        )

    async def search_prices(self, *_: object) -> list[claude.WebListing]:
        self.calls[claude.WebListings] += 1
        return [claude.WebListing(**listing) for listing in evals.CASES[-1]["web"][self.skipped :]]

    async def slow_search(self, *_: object) -> list[claude.WebListing]:
        self.calls[claude.WebListings] += 1
        raise claude.SlowSearchError

    async def measure_box(self, facts: dict[str, Any]) -> Parcel | None:
        self.calls[Parcel] += 1
        if "HP" not in facts["product_name"]:
            return None
        return Parcel(
            weight=self.toner_pounds,
            weight_unit="lb",
            sides=[],
            side_unit="in",
            is_packed=True,
            is_exact=True,
            url="https://www.hp.com",
        )


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    fake = FakeClaude()
    monkeypatch.setattr(claude, "ask", fake.ask)
    monkeypatch.setattr(sizes, "measure_box", fake.measure_box)
    monkeypatch.setattr(searches, "search_prices", fake.search_prices)
    monkeypatch.setattr(research, "search_prices", fake.slow_search)
    return fake


def run_evals(*words: str) -> str | None:
    try:
        asyncio.run(evals.main(words))
    except SystemExit as stopped:
        return str(stopped.code)
    return None


@pytest.mark.parametrize(
    ("words", "calls"),
    [
        ([], 13),
        (["all"], 215),
        (["currency"], 12),
        (["long", "search"], 9),
        (["fields"], 13),
        (["end", "to", "end"], 6),
        (["parts"], 9),
        (["label"], 105),
        (["size"], 2),
    ],
)
def test_good_answers_pass(fake: FakeClaude, words: list[str], calls: int) -> None:
    assert run_evals(*words) is None
    assert fake.calls.total() == calls


def test_an_unknown_name_costs_nothing(fake: FakeClaude) -> None:
    assert "Almost no data" in str(run_evals("typo"))
    assert not fake.calls


def test_a_wrong_price_stops_the_run(fake: FakeClaude) -> None:
    fake.price_factor = 3

    assert "0 of 2 passed" in str(run_evals())
    assert fake.calls.total() == 6


def test_a_wrong_category_stops_the_run(fake: FakeClaude) -> None:
    fake.category = "Books & Magazines > Books"

    assert "0 of 2 passed" in str(run_evals())


def test_a_listing_that_repeats_the_note_stops_the_run(fake: FakeClaude) -> None:
    fake.label_title = f"{LABEL_PRODUCT} NOT FOR RESALE"

    assert "0 of 7 passed" in str(run_evals("label"))


def test_a_wrong_weight_stops_the_run(fake: FakeClaude) -> None:
    fake.toner_pounds = 8

    assert "0 of 2 passed" in str(run_evals("size"))


def test_missing_the_foreign_price_stops_the_run(fake: FakeClaude) -> None:
    fake.skipped = 1

    assert "0 of 1 passed" in str(run_evals("south africa"))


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


def test_the_example_listing_is_valid() -> None:
    assert len(END_TO_END["title"]) <= 80
    assert match_category(END_TO_END["category"])


def test_the_mocked_sales_use_the_search(
    fake: FakeClaude, capsys: pytest.CaptureFixture[str]
) -> None:
    run_evals("end to end")
    assert "4 sales found" in capsys.readouterr().out

    fake.search = "sony wh-1000xm4 overhead noise canceling"
    run_evals("end to end")
    assert "0 sales found" in capsys.readouterr().out
