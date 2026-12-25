from decimal import Decimal

import pytest

from garage_ebay.services.pricing import market_price, payout


def test_market_price_is_the_middle_price() -> None:
    assert market_price([Decimal(70), Decimal(55), Decimal(62)]) == 62
    assert market_price([]) is None


@pytest.mark.parametrize(
    ("price", "expected"),
    [("49.50", "33.96"), ("10.00", "0.16"), ("5.00", "-4.02"), ("10000.00", "8898.75")],
)
def test_payout_after_fees_and_label(price: str, expected: str) -> None:
    assert payout(Decimal(price), Decimal(8)) == Decimal(expected)
