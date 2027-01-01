from collections.abc import Iterable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from garage_ebay.models import Item
from garage_ebay.services.shipping import estimate_shipping

FEE_RATE = Decimal("0.136")
FEE_RATE_ABOVE_CAP = Decimal("0.0235")
FEE_CAP = Decimal(7500)
SALES_TAX_RATE = Decimal("0.06")
MIN_SALES = 3
RECENT = timedelta(days=60)


def to_cents(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def enough_sales(sold_on: Iterable[date], since: date = date.min) -> bool:
    return sum(day >= since for day in sold_on) >= MIN_SALES


def asking_price(item: Item) -> Decimal | None:
    if item.exported_price is not None and not item.is_editable:
        return item.exported_price
    if item.final_price is not None:
        return item.final_price
    if item.market_price is None:
        return None
    discount = item.discount_percent
    if discount is None:
        discount = item.garage.discount_percent
    return max(to_cents(item.market_price * (100 - discount) / 100), Decimal("0.99"))


def payout_before_shipping(price: Decimal) -> Decimal:
    total = price * (1 + SALES_TAX_RATE)
    fee = min(total, FEE_CAP) * FEE_RATE + max(total - FEE_CAP, Decimal(0)) * FEE_RATE_ABOVE_CAP
    order_fee = Decimal("0.30") if total <= 10 else Decimal("0.40")
    return to_cents(price - fee - order_fee)


def payout(item: Item) -> Decimal | None:
    price = item.sold_price or asking_price(item)
    shipping = estimate_shipping(item) if item.shipping_cost is None else item.shipping_cost
    return price and payout_before_shipping(price) - (shipping or 0)
