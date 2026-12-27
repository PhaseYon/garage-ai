from datetime import date
from decimal import Decimal

import pytest

from garage_ebay.services.pricing import enough_sales, payout_before_shipping


def test_only_recent_sales_count_when_a_start_date_is_given() -> None:
    days = [date(2026, 12, 1), date(2026, 11, 1), date(2026, 10, 1)]
    assert enough_sales(days)
    assert enough_sales(days, since=date(2026, 10, 1))
    assert not enough_sales(days, since=date(2026, 10, 2))


@pytest.mark.parametrize(
    ("price", "expected"),
    [("49.50", "41.96"), ("10.00", "8.16"), ("5.00", "3.98"), ("10000.00", "8906.75")],
)
def test_payout_after_fees(price: str, expected: str) -> None:
    assert payout_before_shipping(Decimal(price)) == Decimal(expected)
