"""Database tables, as SQLAlchemy models."""

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Enum, MetaData, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Predictable names for indexes and constraints, so later migrations can find them
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class ItemStatus(enum.StrEnum):
    """The steps you see on the dashboard, in order, plus two side statuses."""

    SCANNED = "scanned"
    PHOTOGRAPHED = "photographed"
    AWAITING_APPROVAL = "awaiting_approval"
    PUBLISHING = "publishing"
    LISTED = "listed"
    ENDED = "ended"
    SOLD = "sold"
    LABEL_PENDING = "label_pending"
    SHIPPED = "shipped"
    FAILED = "failed"
    ARCHIVED = "archived"


# A rescan of the same barcode warns while an item is in one of these: on its way to
# eBay or listed there. Ended, archived and sold boxes are gone or off eBay, so a new
# box with the same barcode is a separate item.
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

    PENDING = "pending"
    MATCHED = "matched"
    FAILED = "failed"


class PriceState(enum.StrEnum):
    """Background job: researching and proposing a price."""

    QUEUED = "queued"
    RESEARCHING = "researching"
    READY = "ready"
    LOW_CONFIDENCE = "low_confidence"
    FAILED = "failed"


class Strategy(enum.StrEnum):
    FAST = "fast"
    PATIENT = "patient"
    DYNAMIC = "dynamic"


def _enum_column[E: enum.StrEnum](enum_cls: type[E], name: str) -> Enum:
    """Store the enum's lowercase value as text, with a CHECK constraint on the allowed values.

    A CHECK constraint is easier to change in later migrations than a Postgres ENUM type.
    """
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [m.value for m in members],
    )


class Item(Base):
    """One physical box."""

    __tablename__ = "items"

    # uuid7 ids sort by creation time, which keeps the index tidy
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)

    # Barcode exactly as scanned: 12 digits (UPC-A) or 13 (EAN-13)
    upc: Mapped[str] = mapped_column(String(13), index=True)

    status: Mapped[ItemStatus] = mapped_column(
        _enum_column(ItemStatus, "item_status"), default=ItemStatus.SCANNED
    )
    match_state: Mapped[MatchState] = mapped_column(
        _enum_column(MatchState, "match_state"), default=MatchState.PENDING
    )
    price_state: Mapped[PriceState] = mapped_column(
        _enum_column(PriceState, "price_state"), default=PriceState.QUEUED
    )
    # Empty means "use the account's default strategy"
    strategy: Mapped[Strategy | None] = mapped_column(_enum_column(Strategy, "strategy"))

    # Filled in by later steps (matching, pricing, publishing, orders)
    sku: Mapped[str | None] = mapped_column(String(64), unique=True)
    epid: Mapped[str | None] = mapped_column(String(32))
    title: Mapped[str | None] = mapped_column(String(80))  # eBay's title limit
    category_id: Mapped[str | None] = mapped_column(String(16))
    aspects: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    condition: Mapped[str | None] = mapped_column(String(32))
    # Money is never a float: Numeric keeps exact cents
    final_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    listed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ebay_offer_id: Mapped[str | None] = mapped_column(String(64))
    ebay_listing_id: Mapped[str | None] = mapped_column(String(64))
    ebay_order_id: Mapped[str | None] = mapped_column(String(64))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
