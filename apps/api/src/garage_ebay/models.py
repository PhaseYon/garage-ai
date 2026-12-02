"""Database tables, as SQLAlchemy models.

Each class here is one table; each `Mapped[...]` attribute is one column. Alembic reads
these classes to draft migrations, so a change here needs a migration to reach the database.
"""

import enum  # Python enums: fixed lists of allowed values (statuses, states)
import uuid  # UUID type and uuid7(), for item ids
from datetime import datetime  # type for timestamp columns
from decimal import Decimal  # exact decimal numbers, used for money
from typing import Any  # "any value", for the free-form JSON column

# Column types and helpers. func.now() = the current date and time, as read by the
# database when the row is written (used for created_at / updated_at).
from sqlalchemy import DateTime, Enum, MetaData, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB  # Postgres's binary, indexable JSON type

# DeclarativeBase: parent class of all tables. Mapped / mapped_column: typed columns.
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Templates for naming indexes and constraints (ix = index, uq = unique, ck = check,
# fk = foreign key, pk = primary key). Predictable names let later migrations find them.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Parent of every table class; holds the shared metadata (the list of all tables)."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# StrEnum members are also plain strings, so ItemStatus.SCANNED == "scanned". That makes
# them easy to store as text and to send as JSON.
class ItemStatus(enum.StrEnum):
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


# A rescan of the same barcode warns while an item is in one of these: on its way to
# eBay or listed there. Ended, archived and sold boxes are gone or off eBay, so a new
# box with the same barcode is a separate item.
# frozenset: a set can't be changed after creation, so no code can accidentally add or
# remove a status at runtime, and "is X in it?" checks are fast.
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


class MatchState(enum.StrEnum):
    """Background job: finding the product for the barcode."""

    PENDING = "pending"  # not looked up yet, or retrying after an eBay outage
    MATCHED = "matched"  # product found
    FAILED = "failed"  # no product found; the dashboard asks you to name it


class PriceState(enum.StrEnum):
    """Background job: researching and proposing a price."""

    QUEUED = "queued"  # waiting for a worker
    RESEARCHING = "researching"  # agent is searching comparable listings
    READY = "ready"  # proposal ready to approve
    LOW_CONFIDENCE = "low_confidence"  # proposal ready but flagged yellow (few comparables)
    FAILED = "failed"  # agent couldn't produce a price


class Strategy(enum.StrEnum):
    """How the pricing agent picks a price."""

    FAST = "fast"  # undercut the cheapest comparable
    PATIENT = "patient"  # around the market median
    DYNAMIC = "dynamic"  # agent decides per item


# `[E: enum.StrEnum]` makes this generic: it works for any of the enums above.
def _enum_column[E: enum.StrEnum](enum_cls: type[E], name: str) -> Enum:
    """Store the enum's lowercase value as text, with a CHECK constraint on the allowed values.

    A CHECK constraint is easier to change in later migrations than a Postgres ENUM type
    (a special column type for a fixed list, which is awkward to alter once created).
    """
    return Enum(
        enum_cls,
        name=name,  # becomes part of the CHECK constraint's name, e.g. ck_items_item_status
        native_enum=False,  # plain text column, not a Postgres ENUM type
        create_constraint=True,  # the database itself rejects values outside the list
        length=32,  # text column size; room for longer state names later
        # Store values ("scanned"), not member names ("SCANNED"), which is the default
        values_callable=lambda members: [m.value for m in members],
    )


class Item(Base):
    """One physical box."""

    __tablename__ = "items"

    # uuid7 ids sort by creation time, which keeps the index tidy. Random ids (uuid4)
    # scatter new rows across the index; sequential numbers would reveal item counts.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)

    # Barcode exactly as scanned: 12 digits (UPC-A) or 13 (EAN-13).
    # index=True: fast lookups by barcode, which every scan does for the duplicate check.
    upc: Mapped[str] = mapped_column(String(13), index=True)

    # Where the box is in its life (what you see) ...
    status: Mapped[ItemStatus] = mapped_column(
        _enum_column(ItemStatus, "item_status"), default=ItemStatus.SCANNED
    )
    # ... and, separately, where each background job is. Separate columns let you keep
    # scanning while jobs run, without the jobs overwriting your step.
    match_state: Mapped[MatchState] = mapped_column(
        _enum_column(MatchState, "match_state"), default=MatchState.PENDING
    )
    price_state: Mapped[PriceState] = mapped_column(
        _enum_column(PriceState, "price_state"), default=PriceState.QUEUED
    )
    # Empty means "use the account's default strategy"
    strategy: Mapped[Strategy | None] = mapped_column(_enum_column(Strategy, "strategy"))

    # Filled in by later steps (matching, pricing, publishing, orders).
    # `X | None` means the column is nullable: empty until that step runs.
    sku: Mapped[str | None] = mapped_column(String(64), unique=True)  # our id for eBay's API
    epid: Mapped[str | None] = mapped_column(String(32))  # eBay catalog product id
    title: Mapped[str | None] = mapped_column(String(80))  # eBay's title limit
    category_id: Mapped[str | None] = mapped_column(String(16))  # eBay category
    # eBay "item specifics" (brand, model, ...), whose keys vary by category
    aspects: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    condition: Mapped[str | None] = mapped_column(String(32))  # e.g. new, open box
    # Money is never a float: Numeric keeps exact cents (floats turn 0.1 + 0.2 into
    # 0.30000000000000004). 10 digits total, 2 after the point.
    final_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # timezone=True stores an exact moment (UTC), not a wall-clock time without a zone
    listed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ebay_offer_id: Mapped[str | None] = mapped_column(String(64))  # eBay's id for our offer
    ebay_listing_id: Mapped[str | None] = mapped_column(String(64))  # the live listing
    ebay_order_id: Mapped[str | None] = mapped_column(String(64))  # the sale

    # server_default: the database fills these in, so they're set even for rows not
    # inserted through this code. onupdate: SQLAlchemy refreshes updated_at on each change.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
