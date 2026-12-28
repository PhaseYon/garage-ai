import asyncio
import json
import sys
from pathlib import Path

from evals.listings import check_listing
from evals.prices import check_price, judge_works

CASES = json.loads((Path(__file__).parent / "cases.json").read_text())


async def main() -> None:
    if not await judge_works(CASES[0]):
        sys.exit("FAIL  The judge accepted bad reasoning or rejected good reasoning. Fix it first.")
    results = [await check_price(case) for case in CASES]
    results += [await check_listing(case) for case in CASES if "listing" in case]
    print(f"\n{sum(results)} of {len(results)} checks passed.")
    sys.exit(not all(results))


if __name__ == "__main__":
    asyncio.run(main())
