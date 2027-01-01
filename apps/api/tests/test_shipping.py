from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from garage_ebay.services.shipping import Parcel, as_size, postage

DAY = date(2027, 1, 2)


@pytest.mark.parametrize(
    ("pounds", "sides", "price"),
    [
        ("0.5", [], "8.41"),
        ("1", [], "10.18"),
        ("1.1", [10, 8, 4], "12.13"),
        ("3", ["15.5", 12, 12], "28.60"),
        ("3", [24, 6, 4], "18.64"),
        ("3", [31, 6, 4], "24.14"),
        ("10", [20, 18, 12], "104.83"),
        ("10", [60, 8, 8], "106.19"),
        ("10", [70, 12, 10], "236.37"),
        ("70", [], "145.16"),
        ("70.1", [], None),
        ("10", [80, 15, 15], None),
    ],
)
def test_postage_follows_the_usps_price_list(
    pounds: str, sides: list[Any], price: str | None
) -> None:
    found = postage(Decimal(pounds), [Decimal(side) for side in sides], DAY)

    assert found == (Decimal(price) if price else None)


def size(**changes: Any) -> dict[str, Any]:
    found = {"weight": 16, "weight_unit": "oz", "sides": [100, 200, 50], "side_unit": "mm"}
    source = {"is_packed": False, "is_exact": False, "url": "https://a.com"}
    return as_size(Parcel.model_validate(found | source | changes))


def test_a_bare_product_gets_room_for_its_box() -> None:
    assert size() == {
        "weight_pounds": Decimal("2.0"),
        "length_inches": Decimal("9.9"),
        "width_inches": Decimal("6.0"),
        "height_inches": Decimal("4.0"),
        "size_source": {"url": "https://a.com", "is_exact": False},
    }


@pytest.mark.parametrize("changes", [{"weight": None}, {"weight": 0}, {"weight": 99999}])
def test_an_impossible_weight_is_ignored(changes: dict[str, Any]) -> None:
    assert size(**changes) == {}


def test_a_weight_counts_without_all_three_sides() -> None:
    assert size(sides=[10, 20]).keys() == {"weight_pounds", "size_source"}
