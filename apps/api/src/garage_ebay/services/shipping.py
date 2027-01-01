from datetime import date
from decimal import ROUND_UP, Decimal
from functools import lru_cache
from math import ceil
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, TypeAdapter

from garage_ebay.models import Item

DATA_FILE = Path(__file__).parents[1] / "data/ground-advantage.json"
MAX_POUNDS = 70
MAX_AROUND = 130
OVERSIZED_AROUND = 108
CUBIC_FOOT = 1728
CUBIC_INCHES_PER_POUND = 139
PACKING_POUNDS = Decimal(1)
PACKING_INCHES = Decimal(2)
POUNDS_PER = {
    "lb": Decimal(1),
    "oz": Decimal(1) / 16,
    "kg": Decimal("2.20462"),
    "g": Decimal("0.00220462"),
}
INCHES_PER = {"in": Decimal(1), "cm": 1 / Decimal("2.54"), "mm": 1 / Decimal("25.4")}
LARGEST_NUMBER = 999
SIDES = ("length_inches", "width_inches", "height_inches")
SIZE_FIELDS = {"weight_pounds", *SIDES}


class Parcel(BaseModel):
    weight: float | None
    weight_unit: Literal["lb", "oz", "kg", "g"]
    sides: list[float]
    side_unit: Literal["in", "cm", "mm"]
    is_packed: bool
    is_exact: bool
    url: str | None


class PriceList(BaseModel):
    starts: date
    zone: int
    under_a_pound: Decimal
    pounds: list[Decimal]
    oversized: Decimal
    over_22_inches: Decimal
    over_30_inches: Decimal
    over_2_cubic_feet: Decimal


@lru_cache
def load_prices() -> list[PriceList]:
    return TypeAdapter(list[PriceList]).validate_json(DATA_FILE.read_text())


def prices_on(day: date) -> PriceList:
    started = [prices for prices in load_prices() if prices.starts <= day]
    return max(started or load_prices(), key=lambda prices: prices.starts)


def postage(pounds: Decimal, sides: list[Decimal], day: date) -> Decimal | None:
    prices = prices_on(day)
    length, width, height = sorted((ceil(side) for side in sides), reverse=True) or (0, 0, 0)
    around = length + 2 * (width + height)
    if pounds > MAX_POUNDS or around > MAX_AROUND:
        return None
    if around > OVERSIZED_AROUND:
        return prices.oversized
    volume = length * width * height
    if volume > CUBIC_FOOT:
        pounds = max(pounds, Decimal(min(ceil(volume / CUBIC_INCHES_PER_POUND), MAX_POUNDS)))
    price = prices.under_a_pound if pounds < 1 else prices.pounds[ceil(pounds) - 1]
    if length > 30:
        price += prices.over_30_inches
    elif length > 22:
        price += prices.over_22_inches
    return price + (prices.over_2_cubic_feet if volume > 2 * CUBIC_FOOT else 0)


def estimate_shipping(item: Item) -> Decimal | None:
    if not item.weight_pounds:
        return None
    sides = [side for name in SIDES if (side := getattr(item, name))]
    return postage(item.weight_pounds, sides if len(sides) == len(SIDES) else [], date.today())


def round_up(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.1"), rounding=ROUND_UP)


def as_size(parcel: Parcel) -> dict[str, Any]:
    weight = Decimal(str(parcel.weight or 0)) * POUNDS_PER[parcel.weight_unit]
    sides = [Decimal(str(side)) * INCHES_PER[parcel.side_unit] for side in parcel.sides]
    if not 0 < weight < LARGEST_NUMBER:
        return {}
    if len(sides) != len(SIDES) or not all(0 < side < LARGEST_NUMBER for side in sides):
        sides = []
    if not parcel.is_packed:
        weight += PACKING_POUNDS
        sides = [side + PACKING_INCHES for side in sides]
    return {
        "weight_pounds": round_up(weight),
        **dict(zip(SIDES, map(round_up, sorted(sides, reverse=True)), strict=False)),
        "size_source": {"url": parcel.url, "is_exact": parcel.is_exact},
    }
