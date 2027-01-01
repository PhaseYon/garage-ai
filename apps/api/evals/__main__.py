import asyncio
import json
import sys
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import Any

from evals.end_to_end import check_end_to_end
from evals.fields import FIELD_CASES, check_fields
from evals.labels import LABEL_CASES, check_label
from evals.prices import check_price, judge_works
from evals.searches import CUT_OFF_CASES, SEARCH_CASES, check_cut_off_search, check_search
from evals.sizes import SIZE_CASES, check_size

CASES = json.loads((Path(__file__).parent / "cases.json").read_text())
QUICK_PRICE_TEST = "Wrong model and accessories mixed in"

Test = tuple[str, Callable[[dict[str, Any]], Awaitable[bool]], dict[str, Any]]

END_TO_END_TESTS: list[Test] = [
    (f"End to end: {case['product']}", check_end_to_end, case)
    for case in CASES
    if "end_to_end" in case
]
PRICE_TESTS: list[Test] = [(case["name"], check_price, case) for case in CASES]
LABEL_TESTS: list[Test] = [(case["name"], check_label, case) for case in LABEL_CASES]
FIELD_TESTS: list[Test] = [(case["name"], check_fields, case) for case in FIELD_CASES]
SIZE_TESTS: list[Test] = [(case["name"], check_size, case) for case in SIZE_CASES]
SEARCH_TESTS: list[Test] = [(case["name"], check_search, case) for case in SEARCH_CASES]
SEARCH_TESTS += [(case["name"], check_cut_off_search, case) for case in CUT_OFF_CASES]
ALL_TESTS = END_TO_END_TESTS + PRICE_TESTS + LABEL_TESTS + FIELD_TESTS + SIZE_TESTS + SEARCH_TESTS


def choose(words: Sequence[str]) -> list[Test]:
    if not words:
        return END_TO_END_TESTS + [test for test in PRICE_TESTS if test[0] == QUICK_PRICE_TEST]
    if list(words) == ["all"]:
        return ALL_TESTS
    wanted = " ".join(words).lower()
    return [test for test in ALL_TESTS if wanted in test[0].lower()]


async def main(words: Sequence[str]) -> None:
    tests = choose(words)
    if not tests:
        names = "\n  ".join(name for name, *_ in ALL_TESTS)
        sys.exit(f"No test has that name. Pick one of these, or all:\n  {names}")
    needs_judge = any(check in (check_end_to_end, check_price) for _, check, _ in tests)
    if needs_judge and not await judge_works(CASES[0]):
        sys.exit("FAIL  The judge accepted bad reasoning or rejected good reasoning. Fix it first.")
    for done, (name, check, case) in enumerate(tests):
        if not await check(case):
            sys.exit(
                f"\nStopped at the first failure. {done} of {len(tests)} passed before {name}."
            )
    print(f"\nAll {len(tests)} passed.")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
