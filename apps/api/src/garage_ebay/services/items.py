import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from garage_ebay.models import ACTIVE_STATUSES, Item, ItemStatus, Preferences, ResearchState
from garage_ebay.services.pricing import asking_price

BARCODE_LENGTHS = (12, 13)
DRAFT_STATUSES = {ItemStatus.SCANNED, ItemStatus.PHOTOGRAPHED, ItemStatus.AWAITING_APPROVAL}
APPROVABLE_STATUSES = {ItemStatus.AWAITING_APPROVAL, ItemStatus.FAILED, ItemStatus.ENDED}
EDITABLE_STATUSES = DRAFT_STATUSES | APPROVABLE_STATUSES | {ItemStatus.APPROVED}
NEXT_STATUSES = {
    ItemStatus.EXPORTED: {ItemStatus.LISTED, ItemStatus.FAILED},
    ItemStatus.LISTED: {ItemStatus.SOLD, ItemStatus.ENDED},
    ItemStatus.SOLD: {ItemStatus.SHIPPED},
}


class ItemRuleError(Exception):
    pass


def is_valid_barcode(code: str) -> bool:
    if len(code) not in BARCODE_LENGTHS or not code.isascii() or not code.isdigit():
        return False

    *body, check = (int(d) for d in code)
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def same_product_codes(code: str) -> tuple[str, ...]:
    if len(code) == 12:
        return (code, "0" + code)
    if code.startswith("0"):
        return (code, code[1:])
    return (code,)


@dataclass(frozen=True)
class ScanResult:
    item: Item | None
    duplicates: Sequence[Item]


def scan_item(session: Session, upc: str, *, confirm_duplicate: bool) -> ScanResult:
    codes = same_product_codes(upc)
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext(upc.zfill(13)))))

    duplicates = session.scalars(
        select(Item)
        .where(Item.upc.in_(codes), Item.status.in_(ACTIVE_STATUSES))
        .order_by(Item.created_at)
    ).all()

    if duplicates and not confirm_duplicate:
        return ScanResult(item=None, duplicates=duplicates)

    item = Item(upc=upc, research_state=ResearchState.WAITING, research_at=func.now())
    session.add(item)
    session.commit()
    session.refresh(item)
    return ScanResult(item=item, duplicates=duplicates)


def list_items(session: Session, *, limit: int, offset: int) -> Sequence[Item]:
    return session.scalars(
        select(Item).order_by(Item.created_at.desc(), Item.id.desc()).limit(limit).offset(offset)
    ).all()


def get_item(session: Session, item_id: uuid.UUID) -> Item | None:
    return session.get(Item, item_id)


def get_preferences(session: Session) -> Preferences:
    preferences = session.get(Preferences, 1)
    if preferences is None:
        session.execute(insert(Preferences).values(id=1).on_conflict_do_nothing())
        preferences = session.get_one(Preferences, 1)
    return preferences


def refresh_draft_status(item: Item, preferences: Preferences) -> None:
    if item.status not in DRAFT_STATUSES:
        return
    if not item.photos:
        item.status = ItemStatus.SCANNED
    elif item.title and asking_price(item, preferences) is not None:
        item.status = ItemStatus.AWAITING_APPROVAL
    else:
        item.status = ItemStatus.PHOTOGRAPHED


def lock_editable(session: Session, item: Item) -> None:
    session.refresh(item, with_for_update=True)
    if item.status not in EDITABLE_STATUSES:
        raise ItemRuleError(f"An item that is {item.status} can't be edited.")


def save_edit(session: Session, item: Item) -> None:
    if item.status is ItemStatus.APPROVED:
        item.status = ItemStatus.AWAITING_APPROVAL
    refresh_draft_status(item, get_preferences(session))
    session.commit()


def update_item(session: Session, item: Item, changes: dict[str, Any]) -> None:
    lock_editable(session, item)
    if changes.keys() & {"market_price", "discount_percent"}:
        item.final_price = None
    for name, value in changes.items():
        setattr(item, name, value)
    save_edit(session, item)


def approve_items(session: Session, ids: Sequence[uuid.UUID]) -> Sequence[Item]:
    items = session.scalars(select(Item).where(Item.id.in_(ids)).with_for_update()).all()
    if len(items) != len(set(ids)):
        raise ItemRuleError("Some of these items no longer exist.")
    preferences = get_preferences(session)
    for item in items:
        price = asking_price(item, preferences)
        name = item.title or item.upc
        if item.status not in APPROVABLE_STATUSES:
            raise ItemRuleError(f"{name} isn't ready for approval.")
        if not item.title or not item.category_id or price is None:
            raise ItemRuleError(f"{name} needs a title, a category and a price.")
        item.final_price = price
        item.status = ItemStatus.APPROVED
        item.export_id = None
    session.commit()
    return items


def set_status(session: Session, item: Item, status: ItemStatus) -> None:
    if status is ItemStatus.ARCHIVED:
        allowed = item.status in EDITABLE_STATUSES
    else:
        allowed = status in NEXT_STATUSES.get(item.status, set())
    if not allowed:
        raise ItemRuleError(f"An item that is {item.status} can't become {status}.")
    item.status = status
    session.commit()
