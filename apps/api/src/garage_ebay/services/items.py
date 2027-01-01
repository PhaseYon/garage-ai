import uuid
from collections.abc import Collection, Iterable, Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from garage_ebay.models import Export, Garage, Item, ItemStatus, ResearchState
from garage_ebay.services.pricing import asking_price
from garage_ebay.services.shipping import SIZE_FIELDS
from garage_ebay.services.specifics import find_rules, fit_specifics

DRAFT_STATUSES = {ItemStatus.SCANNED, ItemStatus.READY}
RESEARCHING = {ResearchState.WAITING, ResearchState.RUNNING}
STAGES_REACHED = {
    ItemStatus.LISTED: 1,
    ItemStatus.ENDED: 1,
    ItemStatus.SOLD: 2,
    ItemStatus.SHIPPED: 3,
}
NEEDED_DATES = {
    "listed_at": "listed_at",
    "sold_at": "sold_at",
    "sold_price": "sold_at",
    "shipping_cost": "sold_at",
    "shipped_at": "shipped_at",
}


class ItemRuleError(Exception):
    pass


def in_garage(garage: Garage) -> tuple[ColumnElement[bool], ...]:
    return Item.garage_id == garage.id, Item.retry_of_id.is_(None)


def list_items(
    session: Session, garage: Garage, ids: Collection[uuid.UUID] | None = None
) -> Sequence[Item]:
    wanted = select(Item).where(*in_garage(garage))
    if ids is not None:
        wanted = wanted.where(Item.id.in_(ids))
    return session.scalars(
        wanted.options(
            selectinload(Item.photos),
            joinedload(Item.export).load_only(Export.starts_at, Export.created_at),
        ).order_by(Item.created_at.desc(), Item.id.desc())
    ).all()


def list_version(session: Session, garage: Garage) -> str:
    changed = func.extract("epoch", Item.updated_at)
    count, total = session.execute(
        select(func.count(), func.sum(changed)).where(*in_garage(garage))
    ).one()
    return f'"{garage.id.hex}-{garage.discount_percent}-{count}-{total}"'


def find_missing(item: Item) -> list[str]:
    needed = {
        "price": asking_price(item),
        "title": item.title,
        "category": item.category_id,
        "brand": item.brand,
        "type": item.item_type,
        **item.specifics,
        "photo": item.photos,
    }
    return [name for name, value in needed.items() if not value]


def is_complete(item: Item) -> bool:
    return item.research_state not in RESEARCHING and not find_missing(item)


def refresh_draft_status(item: Item) -> None:
    if item.status in DRAFT_STATUSES:
        item.status = ItemStatus.READY if is_complete(item) else ItemStatus.SCANNED


def lock_editable(session: Session, item: Item) -> None:
    session.refresh(item, with_for_update=True)
    if not item.is_editable:
        raise ItemRuleError(f"Box {item.number} is {item.status}, so it can't be edited.")


def save_edit(session: Session, item: Item) -> None:
    refresh_draft_status(item)
    item.updated_at = datetime.now(UTC)
    session.commit()


def update_item(session: Session, item: Item, changes: dict[str, Any]) -> None:
    session.refresh(item, with_for_update=True)
    if any(not getattr(item, NEEDED_DATES[name]) for name in changes.keys() & NEEDED_DATES):
        raise ItemRuleError(f"Box {item.number} hasn't got that far yet.")
    if changes.keys() - NEEDED_DATES - {"shelf"}:
        lock_editable(session, item)
        if changes.keys() & {"market_price", "discount_percent"}:
            item.final_price = None
        if changes.keys() & SIZE_FIELDS:
            item.size_source = None
        rules = find_rules(session, changes.get("category_id", item.category_id))
        item.specifics = fit_specifics(rules, {**item.specifics, **changes.pop("specifics", {})})
    for name, value in changes.items():
        setattr(item, name, value)
    save_edit(session, item)


def move_item(item: Item, status: ItemStatus) -> None:
    if item.status is ItemStatus.SCANNED or status is ItemStatus.READY:
        check_complete(item)
    if status is ItemStatus.EXPORTED and not item.export_id:
        raise ItemRuleError(f"Box {item.number} isn't in an export yet.")
    if item.status in DRAFT_STATUSES and status in STAGES_REACHED:
        item.exported_price = asking_price(item)
    export = item.export if item.status is ItemStatus.EXPORTED else None
    item.status = status
    if status is not ItemStatus.READY:
        set_dates(item, goes_live_at=export.starts_at if export else None)


def set_dates(item: Item, goes_live_at: datetime | None) -> None:
    now = datetime.now(UTC)
    dates = item.listed_at or goes_live_at, item.sold_at, item.shipped_at
    reached = STAGES_REACHED.get(item.status, 0)
    item.listed_at, item.sold_at, item.shipped_at = (
        (day or now) if stage <= reached else None for stage, day in enumerate(dates, 1)
    )
    if not item.sold_at:
        item.sold_price = item.shipping_cost = None


def check_complete(item: Item) -> None:
    if item.research_state in RESEARCHING:
        raise ItemRuleError(f"Box {item.number} is still being priced.")
    if missing := find_missing(item):
        raise ItemRuleError(f"Box {item.number} still needs: {', '.join(missing)}.")


def move_items(session: Session, items: Iterable[Item], status: ItemStatus) -> None:
    for item in items:
        move_item(item, status)
    session.commit()


def archive_items(session: Session, items: Iterable[Item], archived: bool) -> None:
    for item in items:
        item.archived_at = datetime.now(UTC) if archived else None
    session.commit()
