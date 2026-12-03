"""Item business rules: barcode checks and scanning with the duplicate warning.

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
Layers. A request passes through: route (HTTP in and out) -> service (the rules: this
file) -> database. Services know nothing about HTTP, so the same rules can run from a
background worker later, and tests can call them directly.

Session and transaction. A session is our conversation with the database for one request.
Its changes form a transaction: commit() saves all of them at once, rollback() discards
all of them. If anything fails before commit(), nothing is half-saved.

Query. A question to the database, built with select(): "items with this barcode whose
status is active". SQLAlchemy writes the SQL and sends our values separately, so a
"barcode" like `1'; DROP TABLE items` stays plain text and never runs as a command.
(Running user input as SQL is called SQL injection.)

Race condition and lock. Two scans of the same barcode arriving at the same instant could
both ask "any duplicates?", both hear "no", and both save. A lock makes the second scan
wait until the first is done, so it sees the first one's item.

Check digit. A barcode's last digit is computed from the others. Scanners occasionally
misread; a wrong digit almost always breaks the math, so we catch it before saving.
"""

import uuid
# What: Python's UUID type.
# Used for: the item_id parameter of get_item().
# Why: type hint, so mypy rejects passing a plain string by mistake.

from collections.abc import Sequence
# What: the type hint for "a read-only list".
# Used for: what query functions return, e.g. list_items().
# Why: callers can loop over results but are told not to modify them.

from dataclasses import dataclass
# What: a decorator that writes a class's constructor for you.
# Used for: ScanResult below.
# Why: a plain result holder doesn't need a hand-written __init__.

from sqlalchemy import func, select
# What: SQLAlchemy query helpers.
# Used for: select(Item) builds a query. func.<name>() calls any SQL function.
# Why: queries are built in Python, checked by mypy, and safe from SQL injection.
# Syntax: select(Item).where(Item.upc == "...") -> SELECT * FROM items WHERE upc = '...'

from sqlalchemy.orm import Session
# What: a database session: one unit of work.
# Used for: every function here receives one, to read and write rows.
# Why: changes are only saved on commit(), so a failure halfway saves nothing.

from garage_ebay.models import ACTIVE_STATUSES, Item
# What: the Item table, and the statuses that count as active.
# Used for: queries and the duplicate check.
# Why: the rule for "active" lives in models.py, next to the statuses.

BARCODE_LENGTHS = (12, 13)
# What: allowed barcode lengths.
# Used for: is_valid_barcode() rejects anything else.
# Why: 12 = UPC-A (North America), 13 = EAN-13 (international); boxes carry one of them.


def is_valid_barcode(code: str) -> bool:
    # What: checks a barcode is well-formed, including its check digit.
    # Used for: "012345678905" -> True. "012345678904" (last digit wrong) -> False.
    # Why: the last digit is a checksum of the others, so a misread digit almost always fails.
    # Syntax: *body, check = digits -> splits a sequence: body = all but the last, check = the last.
    #   enumerate(reversed(body)) -> pairs (0, last digit), (1, second-last), ...
    """True if `code` is a UPC-A or EAN-13 with a correct check digit.

    The last digit is a checksum of the others: from the right, digits are weighted
    3, 1, 3, 1, ... and the check digit brings the total up to a multiple of 10.
    A misread digit almost always breaks it.
    """
    if len(code) not in BARCODE_LENGTHS or not code.isascii() or not code.isdigit():
        return False
    # isascii() first: isdigit() alone also accepts non-English digits (e.g. full-width ones)

    *body, check = (int(d) for d in code)
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check  # amount needed to reach the next multiple of 10


def same_product_codes(code: str) -> tuple[str, ...]:
    # What: every way the same product's barcode can be written.
    # Used for: "012345678905" -> ("012345678905", "0012345678905"), so a rescan finds
    #   the item whichever form the scanner reported.
    # Why: a UPC-A is an EAN-13 with a leading 0; scanners report either form.
    # Syntax: tuple[str, ...] -> a tuple of any number of strings.
    #   code[1:] -> the code without its first character.
    """Every spelling of the same product code.

    A UPC-A is an EAN-13 with a leading 0, so 012345678905 and 0012345678905 are the
    same product, and either can come off a box depending on the scanner.
    """
    if len(code) == 12:
        return (code, "0" + code)
    if code.startswith("0"):
        return (code, code[1:])
    return (code,)  # 13 digits not starting with 0: no 12-digit form exists


@dataclass(frozen=True)
class ScanResult:
    # What: the outcome of a scan.
    # Used for: item set -> saved. item None -> not saved; duplicates lists the existing items.
    # Why: one return value carries both outcomes, so the route decides 201 or 409.
    # Syntax: frozen=True -> fields can't be changed after creation, so the result can't be
    #   altered by accident on its way back to the route.
    """Either the new item, or the active items that already have this barcode."""

    item: Item | None
    duplicates: Sequence[Item]


def scan_item(session: Session, upc: str, *, confirm_duplicate: bool) -> ScanResult:
    # What: saves a scanned box, applying the duplicate rule.
    # Used for: POST /items/scan; later also the mobile app, through the same endpoint.
    # Why: the rule lives here, not in the route, so it's tested without HTTP.
    # Syntax: the bare `*` makes later parameters keyword-only: callers must write
    #   confirm_duplicate=True, so a bare True can't be passed by mistake.
    """Save a scanned box, unless an active item has the same barcode and it isn't confirmed.

    `upc` must already be valid (the request schema checks it).
    """
    codes = same_product_codes(upc)
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext(upc.zfill(13)))))
    # What: a Postgres lock on this product, held until the transaction ends.
    # Used for: two scans of the same barcode at the same moment take turns.
    # Why: otherwise both could pass the duplicate check before either saves.
    # Syntax: hashtext() turns text into the number the lock needs. zfill(13) pads to 13
    #   digits ("012345678905" -> "0012345678905"), so both forms take the same lock.

    duplicates = session.scalars(
        select(Item)
        .where(Item.upc.in_(codes), Item.status.in_(ACTIVE_STATUSES))
        .order_by(Item.created_at)
    ).all()
    # Active items with any form of this barcode, oldest first.
    # Syntax: .in_(codes) -> SQL `upc IN ('012345678905', '0012345678905')`.

    if duplicates and not confirm_duplicate:
        return ScanResult(item=None, duplicates=duplicates)
        # Nothing saved. The lock is released when the request's session closes.

    item = Item(upc=upc)  # every other column takes its default (status=scanned, ...)
    session.add(item)  # stage the new row
    session.commit()  # save it, and release the lock
    session.refresh(item)  # reload values the database filled in (created_at, ...)
    return ScanResult(item=item, duplicates=duplicates)


def list_items(session: Session, *, limit: int, offset: int) -> Sequence[Item]:
    # What: items, newest first, one page at a time.
    # Used for: GET /items?limit=20&offset=40 -> items 41 to 60.
    # Why: pages keep responses small once there are many items.
    # Syntax: offset = how many to skip, limit = how many to return.
    """Newest first."""
    return session.scalars(
        select(Item).order_by(Item.created_at.desc(), Item.id.desc()).limit(limit).offset(offset)
        # Sort by id as a tie-breaker: rows created in the same transaction share a
        # created_at, and uuid7 ids still order them by creation.
    ).all()


def get_item(session: Session, item_id: uuid.UUID) -> Item | None:
    # What: one item by id.
    # Used for: GET /items/{id}.
    # Why: returns None (not an error) when missing, so the route chooses the 404.
    """One item by id, or None if it doesn't exist."""
    return session.get(Item, item_id)  # get() looks up by primary key
