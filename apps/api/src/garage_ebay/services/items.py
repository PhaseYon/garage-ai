"""Item business rules: barcode checks and scanning with the duplicate warning."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from garage_ebay.models import ACTIVE_STATUSES, Item

BARCODE_LENGTHS = (12, 13)  # UPC-A, EAN-13


def is_valid_barcode(code: str) -> bool:
    """True if `code` is a UPC-A or EAN-13 with a correct check digit.

    The last digit is a checksum of the others: from the right, digits are weighted
    3, 1, 3, 1, ... and the check digit brings the total up to a multiple of 10.
    A misread digit almost always breaks it.
    """
    if len(code) not in BARCODE_LENGTHS or not code.isascii() or not code.isdigit():
        return False
    *body, check = (int(d) for d in code)
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def same_product_codes(code: str) -> tuple[str, ...]:
    """Every spelling of the same product code.

    A UPC-A is an EAN-13 with a leading 0, so 012345678905 and 0012345678905 are the
    same product, and either can come off a box depending on the scanner.
    """
    if len(code) == 12:
        return (code, "0" + code)
    if code.startswith("0"):
        return (code, code[1:])
    return (code,)


@dataclass(frozen=True)
class ScanResult:
    """Either the new item, or the active items that already have this barcode."""

    item: Item | None
    duplicates: Sequence[Item]


def scan_item(session: Session, upc: str, *, confirm_duplicate: bool) -> ScanResult:
    """Save a scanned box, unless an active item has the same barcode and it isn't confirmed.

    `upc` must already be valid (the request schema checks it).
    """
    codes = same_product_codes(upc)
    # Holds a lock on this product until the transaction ends, so two scans of the
    # same barcode at the same moment can't both pass the duplicate check. The key is
    # the 13-digit form, so both spellings of one product take the same lock.
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext(upc.zfill(13)))))

    duplicates = session.scalars(
        select(Item)
        .where(Item.upc.in_(codes), Item.status.in_(ACTIVE_STATUSES))
        .order_by(Item.created_at)
    ).all()
    if duplicates and not confirm_duplicate:
        # Nothing saved. The lock is released when the request's session closes.
        return ScanResult(item=None, duplicates=duplicates)

    item = Item(upc=upc)
    session.add(item)
    session.commit()
    session.refresh(item)
    return ScanResult(item=item, duplicates=duplicates)


def list_items(session: Session, *, limit: int, offset: int) -> Sequence[Item]:
    """Newest first."""
    return session.scalars(
        select(Item).order_by(Item.created_at.desc(), Item.id.desc()).limit(limit).offset(offset)
    ).all()


def get_item(session: Session, item_id: uuid.UUID) -> Item | None:
    return session.get(Item, item_id)
