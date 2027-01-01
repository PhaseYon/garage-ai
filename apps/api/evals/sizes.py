from typing import Any

from evals.prices import report
from garage_ebay.services.claude import measure_box
from garage_ebay.services.shipping import as_size

SIZE_CASES: list[dict[str, Any]] = [
    {
        "name": "Size: HP toner whose box weighs 2.4 pounds",
        "product_name": "HP 58A CF258A Black Toner Cartridge",
        "pounds": [2, 3.1],
    },
    {
        "name": "Size: a product that doesn't exist gets no weight",
        "product_name": "Zorblatt QX-99817-ZZ Flange Inverter",
        "pounds": None,
    },
]


async def check_size(case: dict[str, Any]) -> bool:
    parcel = await measure_box({"product_name": case["product_name"], "condition": "new"})
    size = as_size(parcel) if parcel else {}
    pounds, expected = size.get("weight_pounds"), case["pounds"]
    fits = pounds is not None and expected[0] <= pounds <= expected[1] if expected else not pounds
    return report(case["name"], {"weight": fits}, f"Found: {size}")
