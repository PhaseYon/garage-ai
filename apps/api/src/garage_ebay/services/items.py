"""Item business rules: barcode checks and scanning with the duplicate warning.

Services hold the rules; routes only translate HTTP to and from these functions. That
keeps the rules testable without HTTP and reusable by background workers later.
"""

# What: Python's UUID type.
# Used for: the item_id parameter of get_item().
# Why: type hint, so mypy rejects passing a plain string by mistake.
import uuid

# What: the type hint for "a read-only list".
# Used for: what query functions return, e.g. list_items().
# Why: callers can loop over results but are told not to modify them.
from collections.abc import Sequence

# What: a decorator that writes a class's constructor for you.
# Used for: ScanResult below.
# Why: a plain result holder doesn't need a hand-written __init__.
from dataclasses import dataclass

# What: SQLAlchemy query helpers.
# Used for: select(Item) builds a query. func.<name>() calls any SQL function.
# Why: queries are built in Python, checked by mypy, and safe from SQL injection.
# Syntax: select(Item).where(Item.upc == "...") -> SELECT * FROM items WHERE upc = '...'
from sqlalchemy import func, select

# What: a database session: one unit of work.
# Used for: every function here receives one, to read and write rows.
# Why: changes are only saved on commit(), so a failure halfway saves nothing.
from sqlalchemy.orm import Session

# What: the Item table, and the statuses that count as active.
# Used for: queries and the duplicate check.
# Why: the rule for "active" lives in models.py, next to the statuses.
from garage_ebay.models import ACTIVE_STATUSES, Item

# What: allowed barcode lengths.
# Used for: is_valid_barcode() rejects anything else.
# Why: 12 = UPC-A (North America), 13 = EAN-13 (international); boxes carry one of them.
BARCODE_LENGTHS = (12, 13)


# What: checks a barcode is well-formed, including its check digit.
# Used for: "012345678905" -> True. "012345678904" (last digit wrong) -> False.
# Why: the last digit is a checksum of the others, so a misread digit almost always fails.
# Syntax: *body, check = digits -> splits a sequence: body = all but the last, check = the last.
#   enumerate(reversed(body)) -> pairs (0, last digit), (1, second-last), ...
def is_valid_barcode(code: str) -> bool:
    """True if `code` is a UPC-A or EAN-13 with a correct check digit.

    The last digit is a checksum of the others: from the right, digits are weighted
    3, 1, 3, 1, ... and the check digit brings the total up to a multiple of 10.
    A misread digit almost always breaks it.
    """
    # isascii() first: isdigit() alone also accepts non-English digits (e.g. full-width ones)
    if len(code) not in BARCODE_LENGTHS or not code.isascii() or not code.isdigit():
        return False
    *body, check = (int(d) for d in code)
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check  # amount needed to reach the next multiple of 10


# What: every way the same product's barcode can be written.
# Used for: "012345678905" -> ("012345678905", "0012345678905"), so a rescan finds
#   the item whichever form the scanner reported.
# Why: a UPC-A is an EAN-13 with a leading 0; scanners report either form.
# Syntax: tuple[str, ...] -> a tuple of any number of strings. code[1:] -> drop the first character.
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


# What: the outcome of a scan.
# Used for: item set -> saved. item None -> not saved; duplicates lists the existing items.
# Why: one return value carries both outcomes, so the route decides 201 or 409.
# Syntax: frozen=True -> fields can't be changed after creation, so the result can't be
#   altered by accident on its way back to the route.
@dataclass(frozen=True)
class ScanResult:
    """Either the new item, or the active items that already have this barcode."""

    item: Item | None
    duplicates: Sequence[Item]


# What: saves a scanned box, applying the duplicate rule.
# Used for: POST /items/scan; later also the mobile app, through the same endpoint.
# Why: the rule lives here, not in the route, so it's tested without HTTP.
# Syntax: the bare `*` makes later parameters keyword-only: callers must write
#   confirm_duplicate=True, so a bare True can't be passed by mistake.
def scan_item(session: Session, upc: str, *, confirm_duplicate: bool) -> ScanResult:
    """Save a scanned box, unless an active item has the same barcode and it isn't confirmed.

    `upc` must already be valid (the request schema checks it).
    """
    codes = same_product_codes(upc)
    # What: a Postgres lock on this product, held until the transaction ends.
    # Used for: two scans of the same barcode at the same moment take turns.
    # Why: otherwise both could pass the duplicate check before either saves.
    # Syntax: hashtext() turns text into the number the lock needs. zfill(13) pads to 13
    #   digits ("012345678905" -> "0012345678905"), so both forms take the same lock.
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext(upc.zfill(13)))))

    # Active items with any form of this barcode, oldest first.
    # Syntax: .in_(codes) -> SQL `upc IN ('012345678905', '0012345678905')`.
    duplicates = session.scalars(
        select(Item)
        .where(Item.upc.in_(codes), Item.status.in_(ACTIVE_STATUSES))
        .order_by(Item.created_at)
    ).all()
    if duplicates and not confirm_duplicate:
        # Nothing saved. The lock is released when the request's session closes.
        return ScanResult(item=None, duplicates=duplicates)

    item = Item(upc=upc)  # every other column takes its default (status=scanned, ...)
    session.add(item)  # stage the new row
    session.commit()  # save it, and release the lock
    session.refresh(item)  # reload values the database filled in (created_at, ...)
    return ScanResult(item=item, duplicates=duplicates)


# What: items, newest first, one page at a time.
# Used for: GET /items?limit=20&offset=40 -> items 41 to 60.
# Why: pages keep responses small once there are many items.
# Syntax: offset = how many to skip, limit = how many to return.
def list_items(session: Session, *, limit: int, offset: int) -> Sequence[Item]:
    """Newest first."""
    return session.scalars(
        # Sort by id as a tie-breaker: rows created in the same transaction share a
        # created_at, and uuid7 ids still order them by creation.
        select(Item).order_by(Item.created_at.desc(), Item.id.desc()).limit(limit).offset(offset)
    ).all()


# What: one item by id.
# Used for: GET /items/{id}.
# Why: returns None (not an error) when missing, so the route chooses the 404.
def get_item(session: Session, item_id: uuid.UUID) -> Item | None:
    """One item by id, or None if it doesn't exist."""
    return session.get(Item, item_id)  # get() looks up by primary key
