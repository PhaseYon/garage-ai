"""Item business rules: barcode checks and scanning with the duplicate warning.

Services hold the rules; routes only translate HTTP to and from these functions. That
keeps the rules testable without HTTP and reusable by background workers later.
"""

import uuid  # item id type
from collections.abc import Sequence  # "a read-only list" type for query results
from dataclasses import dataclass  # quick class for a plain result object

from sqlalchemy import func, select  # select(): build a query. func: call SQL functions
from sqlalchemy.orm import Session  # one unit of database work (a transaction)

from garage_ebay.models import ACTIVE_STATUSES, Item

BARCODE_LENGTHS = (12, 13)  # UPC-A, EAN-13


def is_valid_barcode(code: str) -> bool:
    """True if `code` is a UPC-A or EAN-13 with a correct check digit.

    The last digit is a checksum of the others: from the right, digits are weighted
    3, 1, 3, 1, ... and the check digit brings the total up to a multiple of 10.
    A misread digit almost always breaks it.
    """
    # isascii() first: isdigit() alone also accepts non-English digits (e.g. full-width ones)
    if len(code) not in BARCODE_LENGTHS or not code.isascii() or not code.isdigit():
        return False
    *body, check = (int(d) for d in code)  # split: all digits but the last, and the last
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check  # amount needed to reach the next multiple of 10


def same_product_codes(code: str) -> tuple[str, ...]:
    """Every spelling of the same product code.

    A UPC-A is an EAN-13 with a leading 0, so 012345678905 and 0012345678905 are the
    same product, and either can come off a box depending on the scanner.
    """
    if len(code) == 12:
        return (code, "0" + code)
    if code.startswith("0"):
        return (code, code[1:])
    return (code,)  # 13 digits not starting with 0: no 12-digit form exists


# frozen=True: fields can't be changed after creation, so a result can't be altered
# by accident on its way back to the route.
@dataclass(frozen=True)
class ScanResult:
    """Either the new item, or the active items that already have this barcode."""

    item: Item | None  # None means "not saved: see duplicates"
    duplicates: Sequence[Item]  # active items with this barcode (empty if none)


# The `*` makes confirm_duplicate keyword-only: callers must write
# confirm_duplicate=True, so a bare True can't be passed by mistake.
def scan_item(session: Session, upc: str, *, confirm_duplicate: bool) -> ScanResult:
    """Save a scanned box, unless an active item has the same barcode and it isn't confirmed.

    `upc` must already be valid (the request schema checks it).
    """
    codes = same_product_codes(upc)
    # Holds a lock on this product until the transaction ends, so two scans of the
    # same barcode at the same moment can't both pass the duplicate check. The key is
    # the 13-digit form, so both spellings of one product take the same lock.
    # hashtext() turns the text into the number Postgres advisory locks need.
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext(upc.zfill(13)))))

    # Active items with any spelling of this barcode, oldest first
    duplicates = session.scalars(
        select(Item)
        .where(Item.upc.in_(codes), Item.status.in_(ACTIVE_STATUSES))
        .order_by(Item.created_at)
    ).all()
    if duplicates and not confirm_duplicate:
        # Nothing saved. The lock is released when the request's session closes.
        return ScanResult(item=None, duplicates=duplicates)

    item = Item(upc=upc)  # every other column takes its default (status=scanned, ...)
    session.add(item)
    session.commit()  # writes the row and releases the lock
    session.refresh(item)  # reloads values the database filled in (created_at, ...)
    return ScanResult(item=item, duplicates=duplicates)


def list_items(session: Session, *, limit: int, offset: int) -> Sequence[Item]:
    """Newest first. limit/offset page through results: offset skips, limit caps."""
    return session.scalars(
        # Sort by id as a tie-breaker: rows created in the same transaction share a
        # created_at, and uuid7 ids still order them by creation.
        select(Item).order_by(Item.created_at.desc(), Item.id.desc()).limit(limit).offset(offset)
    ).all()


def get_item(session: Session, item_id: uuid.UUID) -> Item | None:
    """One item by id, or None if it doesn't exist."""
    return session.get(Item, item_id)  # get() looks up by primary key
