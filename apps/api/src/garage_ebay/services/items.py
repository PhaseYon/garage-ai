from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from garage_ebay.models import (
    Item,
    ItemStatus,
    Preferences,
    ResearchState,
)
from garage_ebay.services.pricing import asking_price
from garage_ebay.services.specifics import find_rules, fit_specifics

DRAFT_STATUSES = {ItemStatus.SCANNED, ItemStatus.READY}
EDITABLE_STATUSES = DRAFT_STATUSES | {ItemStatus.FAILED, ItemStatus.ENDED}
RESEARCHING = {ResearchState.WAITING, ResearchState.RUNNING}
NEXT_STATUSES = {
    ItemStatus.EXPORTED: {ItemStatus.LISTED, ItemStatus.FAILED},
    ItemStatus.LISTED: {ItemStatus.SOLD, ItemStatus.ENDED},
    ItemStatus.SOLD: {ItemStatus.SHIPPED},
    ItemStatus.FAILED: {ItemStatus.READY},
    ItemStatus.ENDED: {ItemStatus.READY},
    ItemStatus.ARCHIVED: {ItemStatus.SCANNED},
}


class ItemRuleError(Exception):
    pass


def list_items(session: Session) -> Sequence[Item]:
    return session.scalars(select(Item).order_by(Item.created_at.desc(), Item.id.desc())).all()


def get_preferences(session: Session) -> Preferences:
    preferences = session.get(Preferences, 1)
    if preferences is None:
        session.execute(insert(Preferences).values(id=1).on_conflict_do_nothing())
        preferences = session.get_one(Preferences, 1)
    return preferences


def is_complete(item: Item, preferences: Preferences) -> bool:
    priced = asking_price(item, preferences) is not None and item.research_state not in RESEARCHING
    details = item.title, item.category_id, item.brand, item.item_type, item.photos
    return priced and all(details) and all(item.specifics.values())


def refresh_draft_status(item: Item, preferences: Preferences) -> None:
    if item.status in DRAFT_STATUSES:
        complete = is_complete(item, preferences)
        item.status = ItemStatus.READY if complete else ItemStatus.SCANNED


def lock_editable(session: Session, item: Item) -> None:
    session.refresh(item, with_for_update=True)
    if item.status not in EDITABLE_STATUSES:
        raise ItemRuleError(f"An item that is {item.status} can't be edited.")


def save_edit(session: Session, item: Item) -> None:
    refresh_draft_status(item, get_preferences(session))
    session.commit()


def update_item(session: Session, item: Item, changes: dict[str, Any]) -> None:
    lock_editable(session, item)
    if changes.keys() & {"market_price", "discount_percent"}:
        item.final_price = None
    specifics = {**item.specifics, **changes.pop("specifics", {})}
    for name, value in changes.items():
        setattr(item, name, value)
    item.specifics = fit_specifics(find_rules(session, item.category_id), specifics)
    save_edit(session, item)


def set_status(session: Session, item: Item, status: ItemStatus) -> None:
    if status is ItemStatus.ARCHIVED:
        allowed = item.status in EDITABLE_STATUSES
    else:
        allowed = status in NEXT_STATUSES.get(item.status, set())
    if not allowed:
        raise ItemRuleError(f"An item that is {item.status} can't become {status}.")
    preferences = get_preferences(session)
    if status is ItemStatus.READY and not is_complete(item, preferences):
        raise ItemRuleError(
            "This item needs a title, photo, price and every field eBay requires first."
        )
    item.status = status
    refresh_draft_status(item, preferences)
    session.commit()
