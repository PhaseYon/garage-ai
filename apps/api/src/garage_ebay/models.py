"""Database tables, as SQLAlchemy models.

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
Database, table, row, column. A database (Postgres here) stores data in tables. A table is
like a spreadsheet with fixed columns: `items` has one row per physical box, and columns
such as upc, status and title. Each column has a type (text, number, date, ...) that
every row must follow.

Model. A Python class describing one table: class Item -> table items. SQLAlchemy, an ORM
("object-relational mapper"), turns Item(upc="012345678905") into SQL for us.

Primary key. The column that uniquely identifies a row: items.id. URLs and (later) other
tables point at an item by its id, never by its barcode, since two boxes can share one.

Nullable. Whether a column may be empty (NULL). title is nullable because it's unknown
until the barcode is matched; upc isn't, because an item can't exist without one.

Index. A lookup structure, like the index at the back of a book, that makes searching a
column fast. Without the index on upc, "is this barcode already scanned?" would mean
reading every row.

Constraints: rules the database itself enforces on every write, whoever does the writing.
    primary key  id is unique and never empty.
    unique       no two rows share a value: two items can't have the same sku.
    check        values must pass a test: status must be one of the listed statuses.
    foreign key  (later) a value must point at a real row: photos.item_id -> items.id.
They're the last line of defence: even a bug in our code, or someone editing rows by
hand, can't save a status like "scaned".

Constraint names and auto-names. Every constraint and index has a name, because changing
or removing one later means naming it: "drop constraint ck_items_item_status". If we
don't choose a name, the database invents one (an auto-name). Postgres would call the sku
rule items_sku_key; other databases, or other versions, may pick differently. A migration
written against one invented name then fails on a database that invented another.
NAMING_CONVENTION below makes every name ours, so it's the same on every database.

Migrations. Postgres never reads this file. Changing a class here changes nothing in the
database until a migration (migrations/versions/) applies the change. Alembic drafts one
by comparing these classes with the database (see migrations/env.py).

Enums and states. A column limited to a fixed list of values. Each item has one status
(the step you see on the dashboard) and two job states (background work in progress).

Comment format used in this codebase (each comment sits BELOW the code it describes;
for a class or function, right under its first line):
    What: what the thing is.  Used for: what it does here.  Why: why this choice.
    Syntax (optional): unusual syntax explained, with a sample input -> output.
"""

import enum
# What: Python's built-in enum module (named, fixed sets of values).
# Used for: ItemStatus, MatchState, PriceState, Strategy below.
# Why: a typo like "scaned" becomes an error instead of a bad value saved silently.

import uuid
# What: Python's built-in UUID module (128-bit unique ids).
# Used for: each item's id, generated with uuid.uuid7().
# Why: ids can be created without asking the database, and don't reveal item counts.

from datetime import datetime
# What: Python's date-and-time type.
# Used for: the type of timestamp columns (created_at, listed_at, ...).
# Why: needed for type hints, so Mapped[datetime] tells mypy what the column holds.

from decimal import Decimal
# What: Python's exact decimal number type.
# Used for: money (final_price).
# Why: floats can't store most decimals exactly: 0.1 + 0.2 == 0.30000000000000004.

from typing import Any
# What: the type hint for "a value of any type".
# Used for: values inside the aspects JSON column, e.g. {"Brand": "Sony", "Ports": 4}.
# Why: eBay's item specifics vary by category, so their values have no single type.

from sqlalchemy import DateTime, Enum, MetaData, Numeric, String, func
# What: SQLAlchemy column types and helpers.
# Used for: DateTime / Numeric / String = column types. Enum = fixed list of values.
#   MetaData = registry of all tables. func = call any SQL function from Python.
# Why: SQLAlchemy writes the SQL for us, the same way on every Postgres database.
# Syntax: func.now() -> SQL NOW(): the current date and time, read by the database.

from sqlalchemy.dialects.postgresql import JSONB
# What: JSONB, Postgres's JSON column type, stored in a parsed (binary) form.
# Used for: the aspects column, e.g. {"Brand": "Sony", "Color": "Black"}.
# Why: "binary" = parsed once on save, so reading keys is fast and they can be indexed;
#   plain JSON stores raw text and re-parses it on every query.

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
# What: SQLAlchemy's ORM building blocks (ORM = tables as Python classes).
# Used for: DeclarativeBase = parent of every table class. Mapped[...] = a typed
#   column. mapped_column(...) = that column's settings (type, default, index).
# Why: typed columns let mypy catch mistakes like item.upc = 123 (should be text).
# Syntax: `upc: Mapped[str] = mapped_column(String(13))` -> column upc VARCHAR(13) NOT NULL
#   `Mapped[str | None]` -> the same column, but nullable (allowed to be empty).

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
# What: name templates for database indexes and constraints.
# Used for: every index / unique rule / check rule / key gets a predictable name.
# Why: migrations find these by name later; Postgres's own auto names can differ.
# Syntax: %(table_name)s and %(column_0_name)s are blanks filled in per use:
#   "ix_%(table_name)s_%(column_0_name)s" + index on items.upc -> "ix_items_upc"
#   "ck_%(table_name)s_%(constraint_name)s" + rule "item_status" -> "ck_items_item_status"
#   Prefixes: ix = index, uq = unique, ck = check, fk = foreign key, pk = primary key.


class Base(DeclarativeBase):
    # What: the parent class of every table class.
    # Used for: `class Item(Base)` registers Item as a table; Base.metadata lists them all.
    # Why: one shared parent applies the naming convention to every table automatically.
    """Parent of every table class; holds the shared metadata (the list of all tables)."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class ItemStatus(enum.StrEnum):
    # What: the item's lifecycle steps, shown on the dashboard.
    # Used for: the items.status column, e.g. scanned -> photographed -> ... -> shipped.
    # Why: StrEnum members are also plain strings (ItemStatus.SCANNED == "scanned"), so they
    #   store as text and send as JSON with no conversion.
    # Syntax: NAME = "value" -> code uses the NAME, the database and API see the "value".
    """The steps you see on the dashboard, in order, plus two side statuses."""

    SCANNED = "scanned"  # barcode captured
    PHOTOGRAPHED = "photographed"  # box photo saved
    AWAITING_APPROVAL = "awaiting_approval"  # photo and price proposal ready for you
    PUBLISHING = "publishing"  # approved; being sent to eBay
    LISTED = "listed"  # live on eBay
    ENDED = "ended"  # you ended the listing; can be relisted
    SOLD = "sold"  # a buyer paid
    LABEL_PENDING = "label_pending"  # waiting for you to buy and print the label
    SHIPPED = "shipped"  # eBay reported tracking
    FAILED = "failed"  # side status: something broke; shown with a retry button
    ARCHIVED = "archived"  # side status: not selling this one


ACTIVE_STATUSES = frozenset(
    {
        ItemStatus.SCANNED,
        ItemStatus.PHOTOGRAPHED,
        ItemStatus.AWAITING_APPROVAL,
        ItemStatus.PUBLISHING,
        ItemStatus.LISTED,
        ItemStatus.FAILED,
    }
)
# What: the statuses in which a box counts as "active" (on its way to eBay, or listed).
# Used for: the duplicate warning. Rescanning a barcode warns if an item is in one of
#   these. Ended, archived and sold boxes are gone or off eBay, so a new box is separate.
# Why: frozenset = a set that can't be changed after creation, so no code can add or
#   remove a status by accident at runtime, and "is X in it?" checks are instant.
# Syntax: frozenset({...}) -> {...} is a set literal; frozenset() makes it read-only.


class MatchState(enum.StrEnum):
    # What: progress of the background job that finds the product for a barcode.
    # Used for: the items.match_state column, e.g. pending -> matched.
    # Why: separate from status, so jobs update their own column while you keep scanning.
    """Background job: finding the product for the barcode."""

    PENDING = "pending"  # not looked up yet, or retrying after an eBay outage
    MATCHED = "matched"  # product found
    FAILED = "failed"  # no product found; the dashboard asks you to name it


class PriceState(enum.StrEnum):
    # What: progress of the background job that proposes a price.
    # Used for: the items.price_state column, e.g. queued -> researching -> ready.
    # Why: separate column, for the same reason as MatchState.
    """Background job: researching and proposing a price."""

    QUEUED = "queued"  # waiting for a worker
    RESEARCHING = "researching"  # agent is searching comparable listings
    READY = "ready"  # proposal ready to approve
    LOW_CONFIDENCE = "low_confidence"  # proposal ready but flagged yellow (few comparables)
    FAILED = "failed"  # agent couldn't produce a price


class Strategy(enum.StrEnum):
    # What: the pricing approaches the agent can follow.
    # Used for: the items.strategy column; empty means "use the account's default".
    # Why: lets you price one item differently from your usual approach.
    """How the pricing agent picks a price."""

    FAST = "fast"  # undercut the cheapest comparable
    PATIENT = "patient"  # around the market median
    DYNAMIC = "dynamic"  # agent decides per item


def _enum_column[E: enum.StrEnum](enum_cls: type[E], name: str) -> Enum:
    # What: a helper that builds the column type for any of the enums above.
    # Used for: status, match_state, price_state and strategy all call it.
    # Why: one place holds the storage rules, so all four columns are stored the same way.
    # Syntax: `[E: enum.StrEnum]` makes the function generic: E stands for whichever enum is
    #   passed in. _enum_column(ItemStatus, "item_status") -> E is ItemStatus.
    """Store the enum's lowercase value as text, with a CHECK constraint on the allowed values.

    A CHECK constraint is easier to change in later migrations than a Postgres ENUM type
    (a special column type for a fixed list, which is awkward to alter once created).
    """
    return Enum(
        enum_cls,
        name=name,  # part of the CHECK rule's name: "item_status" -> ck_items_item_status
        native_enum=False,  # a plain text column, not a Postgres ENUM type
        create_constraint=True,  # the database itself rejects values outside the list
        length=32,  # text column size; room for longer state names later
        values_callable=lambda members: [m.value for m in members],
        # Store values ("scanned"), not member names ("SCANNED"), which is the default.
        # Syntax: lambda members: [...] = a one-line unnamed function; [m.value for m in
        #   members] = a list of each member's value -> ["scanned", "photographed", ...]
    )


class Item(Base):
    # What: the items table: one row per physical box.
    # Used for: everything the app knows about a box, from scan to shipment.
    # Why: one row per box (not per product), so two identical boxes are two rows.
    # Syntax: __tablename__ sets the table's name in the database.
    """One physical box."""

    __tablename__ = "items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    # What: the item's unique id (primary key).
    # Used for: URLs like GET /items/01a23449-e9c7-74aa-84a2-570d3b26dd21.
    # Why: uuid7 ids start with a timestamp, so new rows land at the end of the index
    #   (fast inserts); random uuid4s scatter them, and counters reveal how many items exist.
    # Syntax: default=uuid.uuid7 passes the function itself (no parentheses), so
    #   SQLAlchemy calls it once per new row; uuid.uuid7() would reuse one id for all.

    upc: Mapped[str] = mapped_column(String(13), index=True)
    # What: the barcode exactly as scanned: 12 digits (UPC-A) or 13 (EAN-13).
    # Used for: identifying the product, and finding duplicates when you rescan.
    # Why: index=True builds a lookup structure, so every scan's duplicate check stays
    #   fast; without it Postgres would read every row.

    status: Mapped[ItemStatus] = mapped_column(
        _enum_column(ItemStatus, "item_status"), default=ItemStatus.SCANNED
    )
    # What: where the box is in its life: the step you see.
    # Used for: the dashboard's columns, e.g. "Awaiting approval".
    # Why: default=SCANNED, so a new row is correct without the caller setting it.

    match_state: Mapped[MatchState] = mapped_column(
        _enum_column(MatchState, "match_state"), default=MatchState.PENDING
    )
    price_state: Mapped[PriceState] = mapped_column(
        _enum_column(PriceState, "price_state"), default=PriceState.QUEUED
    )
    # What: progress of the two background jobs (product match, price proposal).
    # Used for: showing "matching..." or "price ready" beside an item.
    # Why: separate from status, so a job finishing never overwrites the step you're on.

    strategy: Mapped[Strategy | None] = mapped_column(_enum_column(Strategy, "strategy"))
    # What: this item's pricing strategy, if you set one.
    # Used for: pricing one box "patient" while your default is "fast".
    # Why: nullable (empty = account default), so changing the default affects every
    #   item you haven't overridden.

    # The columns below are filled in by later steps (matching, pricing, publishing,
    # orders), so they're nullable: empty until that step runs.

    sku: Mapped[str | None] = mapped_column(String(64), unique=True)
    # What: our own id for the item, sent to eBay.
    # Used for: eBay's Inventory API identifies items by a seller-chosen SKU.
    # Why: unique=True, because two items with one SKU would overwrite each other on eBay.

    epid: Mapped[str | None] = mapped_column(String(32))
    # What: eBay's catalog product id (ePID), set when the barcode is matched.
    # Used for: publishing with it auto-fills brand, model and specs on eBay.
    # Why: text, not a number, because eBay treats it as an identifier, not math.

    title: Mapped[str | None] = mapped_column(String(80))
    # What: the listing title.
    # Used for: the headline buyers see, e.g. "Sony WH-1000XM4 Wireless Headphones".
    # Why: String(80) because eBay rejects titles longer than 80 characters.

    category_id: Mapped[str | None] = mapped_column(String(16))
    # What: eBay's category id.
    # Used for: where the listing appears, e.g. Headphones; it sets the required specifics.
    # Why: text, because eBay treats category ids as identifiers.

    aspects: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # What: eBay "item specifics" for this product.
    # Used for: filters buyers use, e.g. {"Brand": "Sony", "Connectivity": "Bluetooth"}.
    # Why: JSONB, because the keys differ per category and don't fit fixed columns.
    # Syntax: dict[str, Any] = a dictionary with text keys and values of any type.

    condition: Mapped[str | None] = mapped_column(String(32))
    # What: the item's condition.
    # Used for: eBay's condition field, e.g. "NEW" or "NEW_OTHER" (open box).
    # Why: text for now; it becomes a fixed list once we use eBay's condition values.

    final_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # What: the approved price.
    # Used for: the price eBay lists, e.g. 24.99.
    # Why: Numeric keeps exact cents; a float could store 24.99 as 24.989999999...
    # Syntax: Numeric(10, 2) -> up to 10 digits, 2 after the point: max 99999999.99.

    listed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # What: when the listing went live on eBay.
    # Used for: "days to sell" and the markdown rule for listings that sit too long.
    # Why: timezone=True stores an exact moment (UTC), so it reads correctly anywhere.

    ebay_offer_id: Mapped[str | None] = mapped_column(String(64))
    ebay_listing_id: Mapped[str | None] = mapped_column(String(64))
    ebay_order_id: Mapped[str | None] = mapped_column(String(64))
    # What: eBay's ids for our offer, the live listing, and the sale.
    # Used for: calls back to eBay, e.g. ending a listing needs ebay_offer_id.
    # Why: stored so we never have to search eBay to find our own items.

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # What: when the row was created and last changed.
    # Used for: sorting (newest first) and debugging ("when did this change?").
    # Why: server_default makes the database fill these, so rows inserted any other
    #   way get them too; onupdate makes SQLAlchemy refresh updated_at on every change.
    # Syntax: func.now() -> SQL NOW() -> the current date and time, e.g.
    #   2026-12-02 01:06:28+00.
