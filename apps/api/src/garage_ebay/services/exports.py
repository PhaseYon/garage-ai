import csv
import html
import io
import re
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from itertools import chain
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from garage_ebay.config import get_settings
from garage_ebay.models import Condition, Export, Garage, Item, ItemStatus
from garage_ebay.services.garages import next_batch
from garage_ebay.services.items import DRAFT_STATUSES, ItemRuleError, check_complete
from garage_ebay.services.photos import photo_link
from garage_ebay.services.pricing import asking_price

DATA = Path(__file__).parents[1] / "data"
DRAFT_HEADER = (DATA / "draft-header.csv").read_bytes().decode()
LIVE_HEADER = (DATA / "live-header.csv").read_bytes().decode()
DRAFT_CONDITIONS = {Condition.NEW: "NEW", Condition.USED: "USED"}
LIVE_CONDITIONS = {
    Condition.NEW: 1000,
    Condition.OPEN_BOX: 1500,
    Condition.USED: 3000,
    Condition.FOR_PARTS: 7000,
}
EXPORTABLE = {ItemStatus.READY, ItemStatus.FAILED, ItemStatus.ENDED}
LIVE_ACTION = "Add"
GO_LIVE_AFTER = timedelta(hours=24)
MAX_PHOTOS = 12
SELLING_RULES = {
    "*Format": "FixedPrice",
    "*Duration": "GTC",
    "*Quantity": 1,
    "ShippingType": "Flat",
    "ShippingService-1:Option": "USPSPriority",
    "ShippingService-1:Cost": "0.00",
    "*DispatchTimeMax": 3,
    "*ReturnsAcceptedOption": "ReturnsAccepted",
    "ReturnsWithinOption": "Days_30",
    "RefundOption": "MoneyBack",
    "ShippingCostPaidByOption": "Buyer",
}


def one_line(text: str) -> str:
    return " ".join(text.split()).lstrip("=@ ")


def as_html(text: str) -> str:
    paragraphs = (one_line(p) for p in re.split(r"\n\s*\n", text))
    return "".join(f"<p>{html.escape(p, quote=False)}</p>" for p in paragraphs if p)


def draft_row(item: Item) -> dict[str, object]:
    return {
        "Action": "Draft",
        "Custom label (SKU)": item.sku,
        "Category ID": item.category_id,
        "Title": one_line(item.title or ""),
        "Price": item.exported_price,
        "Quantity": 1,
        "Condition ID": DRAFT_CONDITIONS.get(item.condition),
        "Description": as_html(item.description or ""),
        "Format": "FixedPrice",
    }


def live_row(item: Item, starts_at: datetime) -> dict[str, object]:
    return SELLING_RULES | {
        "*Action": LIVE_ACTION,
        "CustomLabel": item.sku,
        "*Category": item.category_id,
        "*Title": one_line(item.title or ""),
        "ScheduleTime": f"{starts_at:%Y-%m-%d %H:%M:%S}",
        "*ConditionID": LIVE_CONDITIONS[item.condition],
        "*C:Brand": one_line(item.brand or ""),
        "*C:Type": one_line(item.item_type or ""),
        "*Location": one_line(item.garage.ships_from),
        "PicURL": "|".join(photo_link(photo.id) for photo in item.photos[:MAX_PHOTOS]),
        "*Description": as_html(item.description or item.title or ""),
        "*StartPrice": item.exported_price,
        **{f"C:{name}": one_line(value or "") for name, value in item.specifics.items()},
    }


def build_csv(header: str, rows: Iterable[dict[str, object]]) -> str:
    *_, last_line = header.splitlines()
    action, *columns = next(csv.reader([last_line]))
    names = [action.partition("(")[0], *columns]
    rows = list(rows)
    extra = [name for name in dict.fromkeys(chain(*rows)) if name not in names]
    output = io.StringIO(newline="")
    output.write(header.removesuffix(f"{last_line}\r\n"))
    csv.writer(output).writerow([action, *columns, *extra])
    writer = csv.DictWriter(output, [*names, *extra])
    writer.writerows(rows)
    return output.getvalue()


def build_drafts(items: Sequence[Item]) -> str:
    return build_csv(DRAFT_HEADER, map(draft_row, items))


def build_listings(items: Sequence[Item], starts_at: datetime) -> str:
    return build_csv(LIVE_HEADER, (live_row(item, starts_at) for item in items))


def goes_live() -> bool:
    return bool(get_settings().s3_bucket)


def create_export(session: Session, garage: Garage, items: Sequence[Item]) -> Export:
    if goes_live() and not garage.ships_from:
        raise ItemRuleError("Add the town you ship from in Settings first. eBay asks for it.")
    if any(item.archived_at or item.status not in EXPORTABLE for item in items):
        raise ItemRuleError("Only boxes that are ready can be exported.")
    for item in items:
        check_complete(item)
        item.exported_price = asking_price(item)
    starts_at = datetime.now(UTC) + GO_LIVE_AFTER if goes_live() else None
    content = build_listings(items, starts_at) if starts_at else build_drafts(items)
    export = Export(
        garage_id=garage.id,
        batch=next_batch(session, garage),
        item_count=len(items),
        content=content,
        starts_at=starts_at,
    )
    session.add(export)
    for item in items:
        item.export = export
        item.status = ItemStatus.EXPORTED
        item.listed_at = item.sold_at = item.shipped_at = None
        item.sold_price = item.shipping_cost = None
    session.commit()
    return export


def undo_export(session: Session, export: Export) -> None:
    items = session.scalars(
        select(Item).where(Item.export_id == export.id).order_by(Item.id).with_for_update()
    ).all()
    if any(item.status not in DRAFT_STATUSES | {ItemStatus.EXPORTED} for item in items):
        raise ItemRuleError("Some of these boxes have moved on, so this export can't be undone.")
    for item in items:
        item.export = None
        if item.status is ItemStatus.EXPORTED:
            item.status = ItemStatus.READY
    session.delete(export)
    session.commit()


def list_exports(session: Session, garage: Garage) -> Sequence[Export]:
    return session.scalars(
        select(Export)
        .where(Export.garage_id == garage.id)
        .options(defer(Export.content))
        .order_by(Export.created_at.desc(), Export.id.desc())
    ).all()
