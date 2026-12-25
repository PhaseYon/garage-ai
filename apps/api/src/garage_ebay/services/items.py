import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from garage_ebay.models import ACTIVE_STATUSES, Item

BARCODE_LENGTHS = (12, 13)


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

    item = Item(upc=upc)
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
