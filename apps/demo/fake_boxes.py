import io
import json
import random
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from garage_ebay.models import (
    Export,
    Garage,
    Item,
    ItemStatus,
    Member,
    Photo,
    PriceRun,
    ResearchState,
    Role,
)
from garage_ebay.services.exports import GO_LIVE_AFTER, build_listings
from garage_ebay.services.photos import label_keys, photo_key
from garage_ebay.services.pricing import asking_price
from garage_ebay.services.specifics import find_rules, fit_specifics
from garage_ebay.services.storage import storage

YOU, DAD, MIA, SAM = (f"{name}@example.com" for name in ("you", "dad", "mia", "sam"))
PRODUCTS = json.loads((Path(__file__).parent / "static/garage.json").read_text())
SHELVES = ["A1", "A2", "A3", "B1", "B2", "C1", None]
SIDE = 640
LOOKS = [
    ("#c9a06c", "#a98250", "#dfbd8f"),
    ("#b98d5b", "#987143", "#d3ad7d"),
    ("#e7e6e2", "#c6c4bd", "#f6f5f2"),
    ("#3a4a6b", "#2b3851", "#51648c"),
]
FLOORS = ["#dfe2e7", "#e6e2dc", "#d9dedb"]
TAPE = "#e9dcc0"


@dataclass
class Box:
    status: ItemStatus
    exported: float | None = None
    sold: float | None = None
    changes: dict[str, Any] = field(default_factory=dict)
    photos: int = 2


S = ItemStatus
SOLD_DAYS = [80, 76, 74, 69, 66, 60, 55, 54, 46, 44, 41, 40, 33, 30, 27, 25, 22, 19, 15, 13, 12, 8]
EXPORT_DAYS = [95, 84, 72, 61, 49, 38, 29, 20, 11, 6]
LISTED_ON = [38, 38, 29, 29, 29, 20, 20, 20, 11, 11, 11, 11, 6, 6]
LATE, SOON, TODAY = 6.2, 1.9, 0.08
WENT_LIVE, GOES_LIVE = 1.13, 0.17
UNPRICED = {"market_price": None, "title": None, "category_id": None, "brand": None}


def box_plans() -> Iterator[Box]:
    for sold in SOLD_DAYS:
        yield Box(S.SHIPPED, next(d for d in reversed(EXPORT_DAYS) if d > sold + 1.5), sold)
    yield from (Box(S.SOLD, 11, LATE), Box(S.SOLD, 11, SOON), Box(S.SOLD, 20, SOON))
    yield Box(S.SOLD, 6, TODAY)
    yield from (Box(S.LISTED, exported) for exported in LISTED_ON)
    yield from (Box(S.EXPORTED, WENT_LIVE) for _ in range(2))
    yield from (Box(S.EXPORTED, GOES_LIVE) for _ in range(3))
    yield Box(S.FAILED, 6)
    yield Box(S.ENDED, 38)
    yield Box(S.SHIPPED, 61, 47, {"archived_at": datetime.now(UTC)})
    yield from (Box(S.READY) for _ in range(4))
    yield Box(S.READY, changes={"research_state": ResearchState.LOW_CONFIDENCE})
    yield Box(S.SCANNED, photos=0)
    yield Box(S.SCANNED, changes={"category_id": None})
    yield Box(
        S.SCANNED,
        changes=UNPRICED
        | {"research_state": ResearchState.FAILED, "research_error": "No sales were found."},
    )
    yield Box(
        S.SCANNED,
        changes=UNPRICED | {"product_name": None, "research_state": ResearchState.NEEDS_NAME},
    )


def part_number(title: str) -> str:
    return next((w for w in title.split()[1:] if any(c.isdigit() for c in w)), title.split()[1])


def draw_label(draw: ImageDraw.ImageDraw, at: tuple[int, int], size: float, title: str) -> None:
    x, y = at
    brand, part = title.split()[0], part_number(title)
    width, height = int(210 * size), int(130 * size)
    draw.rectangle((x, y, x + width, y + height), fill="#fdfdfb", outline="#b9b6ae")
    big, small = (ImageFont.load_default(size=points * size) for points in (26, 14))
    inside = x + int(12 * size)
    draw.text((inside, y + 8 * size), brand, fill="#17171c", font=big)
    draw.text((inside, y + 40 * size), part, fill="#17171c", font=big)
    draw.text((inside, y + 74 * size), " ".join(title.split()[2:5]), fill="#50535c", font=small)
    bars = random.Random(part)
    left = float(inside)
    while left < x + width - 14 * size:
        bar = bars.choice((1, 2, 3)) * size
        draw.rectangle((left, y + 98 * size, left + bar, y + 120 * size), fill="#17171c")
        left += bar + bars.choice((2, 3)) * size


def as_jpeg(image: Image.Image, comment: str = "") -> bytes:
    output = io.BytesIO()
    image.save(output, "JPEG", quality=85, comment=comment)
    return output.getvalue()


def draw_photo(title: str, view: int) -> bytes:
    pick = random.Random(f"{title} {view}")
    look = LOOKS[random.Random(title).choice((0, 0, 0, 1, 1, 2, 3))]
    image = Image.new("RGB", (SIDE, SIDE), FLOORS[view % len(FLOORS)])
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 430, SIDE, SIDE), fill="#c9ccd1")
    left, top = pick.randint(70, 110), pick.randint(190, 240)
    width, height, depth = pick.randint(350, 400), pick.randint(230, 290), pick.randint(70, 110)
    right, bottom = left + width, top + height
    draw.ellipse((left - 20, bottom - 30, right + depth + 30, bottom + 40), fill="#adb1b8")
    front, side, lid = look
    draw.rectangle((left, top, right, bottom), fill=front)
    back, far = top - depth, right + depth
    draw.polygon([(right, top), (far, back), (far, bottom - depth), (right, bottom)], fill=side)
    draw.polygon([(left, top), (left + depth, back), (far, back), (right, top)], fill=lid)
    tape, edge = left + width // 2 - 22, left + width // 2 + 22
    across = [(tape, top), (tape + depth, back), (edge + depth, back), (edge, top)]
    draw.polygon(across, fill=TAPE)
    draw.rectangle((tape, top, edge, top + 46), fill=TAPE)
    draw_label(draw, (left + 34, bottom - 165), 1.05, title)
    return as_jpeg(image)


def draw_label_photo(title: str) -> bytes:
    image = Image.new("RGB", (SIDE, SIDE), LOOKS[0][0])
    draw_label(ImageDraw.Draw(image), (40, 150), 2.6, title)
    return as_jpeg(image, title)


def sample_sales(title: str, price: int, pick: random.Random) -> list[dict[str, Any]]:
    today = datetime.now(UTC).date()
    sales: list[dict[str, Any]] = [
        {
            "title": title,
            "url": "https://example.com/sample",
            "source": "Sample sales",
            "total_price": str(round(price * pick.uniform(0.88, 1.12), 2)),
            "sold_on": str(today - timedelta(days=pick.randint(3, 50))),
            "condition": "New",
        }
        for _ in range(5)
    ]
    sales[-1] |= {"total_price": "9.00", "used": False, "reason": "For parts"}
    return sales


def make_item(
    session: Session, garage: Garage, plan: Box, product: Sequence[Any], pick: random.Random
) -> Item:
    title, kind, category, price = product
    now = datetime.now(UTC)
    scanned = now - timedelta(days=(plan.exported or 0) + pick.uniform(0.1, 1.6))
    item = Item(
        garage=garage,
        created_at=scanned,
        status=plan.status,
        research_state=ResearchState.READY,
        product_name=title,
        title=title,
        brand="HP",
        item_type=kind,
        category_id=category,
        description=f"{title}.\n\nNew in its original box. Made up for the test app.",
        market_price=Decimal(price),
        weight_pounds=Decimal(pick.choice((15, 21, 34, 48, 62))) / 10,
        length_inches=Decimal(14),
        width_inches=Decimal(10),
        height_inches=Decimal(6),
        size_source={"url": "https://example.com/sample", "is_exact": pick.random() < 0.7},
        shelf=pick.choice(SHELVES),
        label_count=1,
        specifics={},
        photos=[Photo() for _ in range(plan.photos)],
    )
    for name, value in plan.changes.items():
        setattr(item, name, value)
    rules = find_rules(session, item.category_id)
    first = {name: rules.suggestions.get(name, ["Universal"])[0] for name in rules.required}
    item.specifics = fit_specifics(rules, first)
    if item.market_price:
        item.price_runs = [
            PriceRun(
                comparables=sample_sales(title, price, pick),
                reasoning="Most of these sold close to this price in the last two months.",
                market_price=item.market_price,
            )
        ]
    if plan.exported:
        item.exported_price = asking_price(item)
    if plan.exported and plan.status not in (S.EXPORTED, S.FAILED):
        item.listed_at = now - timedelta(days=plan.exported) + GO_LIVE_AFTER
    if plan.sold:
        item.sold_at = now - timedelta(days=plan.sold)
        item.sold_price = asking_price(item)
    if plan.sold and plan.status is S.SHIPPED:
        item.shipped_at = now - timedelta(days=plan.sold - pick.uniform(0.4, 2.2))
        if plan.sold != SOLD_DAYS[-1]:
            item.shipping_cost = Decimal(pick.choice((825, 940, 1110, 1275))) / 100
    return item


def save_exports(session: Session, garage: Garage, items: dict[Item, float]) -> None:
    for batch, days in enumerate(sorted(set(items.values()), reverse=True), 1):
        created = datetime.now(UTC) - timedelta(days=days)
        inside = [item for item, exported in items.items() if exported == days]
        export = Export(
            garage_id=garage.id,
            batch=batch,
            item_count=len(inside),
            content=build_listings(inside, created + GO_LIVE_AFTER),
            created_at=created,
            starts_at=created + GO_LIVE_AFTER,
        )
        for item in inside:
            item.export = export
        session.add(export)
        garage.last_batch = batch


def add_boxes(
    session: Session, garage: Garage, plans: Sequence[Box], products: Sequence[Sequence[Any]]
) -> None:
    pick = random.Random(garage.name)
    made = [
        (make_item(session, garage, plan, product, pick), plan)
        for plan, product in zip(plans, products, strict=False)
    ]
    made.sort(key=lambda pair: pair[0].created_at)
    for number, (item, _) in enumerate(made, 1):
        item.number = number
    garage.last_number = len(made)
    session.add_all(item for item, _ in made)
    session.flush()
    save_exports(session, garage, {item: plan.exported for item, plan in made if plan.exported})
    for item, _ in made:
        title = item.title or "Unreadable label"
        storage().write(label_keys(item)[0], draw_label_photo(title))
        for view, photo in enumerate(item.photos):
            storage().write(photo_key(photo.id), draw_photo(title, view))


def fill(session: Session) -> None:
    now = datetime.now(UTC)
    yours = Garage(name="Your garage", ships_from="Springfield, IL", monthly_goal=Decimal(600))
    hers = Garage(name="Mia's garage", ships_from="Portland, OR", discount_percent=10)
    session.add_all(
        Member(garage=garage, email=email, role=role, joined_at=joined)
        for garage, email, role, joined in (
            (yours, YOU, Role.ADMIN, now - timedelta(days=100)),
            (yours, DAD, Role.VIEWER, now - timedelta(days=60)),
            (yours, MIA, Role.EDITOR, now - timedelta(days=21)),
            (yours, SAM, Role.VIEWER, None),
            (hers, MIA, Role.ADMIN, now - timedelta(days=21)),
        )
    )
    session.flush()
    plans = list(box_plans())
    add_boxes(session, yours, plans, PRODUCTS)
    add_boxes(session, hers, [Box(S.SOLD, 11, 1), Box(S.LISTED, 6), Box(S.READY)], PRODUCTS[-3:])
    session.commit()
