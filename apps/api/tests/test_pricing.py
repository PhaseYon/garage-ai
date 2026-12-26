from decimal import Decimal

import pytest

from garage_ebay.services.pricing import market_price, payout_before_shipping


def test_market_price_is_the_middle_price() -> None:
    assert market_price([Decimal(70), Decimal(55), Decimal(62)]) == 62
    assert market_price([]) is None


@pytest.mark.parametrize(
    ("price", "expected"),
    [("49.50", "41.96"), ("10.00", "8.16"), ("5.00", "3.98"), ("10000.00", "8906.75")],
)
def test_payout_after_fees(price: str, expected: str) -> None:
    assert payout_before_shipping(Decimal(price)) == Decimal(expected)
