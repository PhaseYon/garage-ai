import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Enum, MetaData, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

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
    PENDING = "pending"
    MATCHED = "matched"
    FAILED = "failed"


class PriceState(enum.StrEnum):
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
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [m.value for m in members],
    )


class Item(Base):
    __tablename__ = "items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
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
    strategy: Mapped[Strategy | None] = mapped_column(_enum_column(Strategy, "strategy"))
    sku: Mapped[str | None] = mapped_column(String(64), unique=True)
    epid: Mapped[str | None] = mapped_column(String(32))
    title: Mapped[str | None] = mapped_column(String(80))
    category_id: Mapped[str | None] = mapped_column(String(16))
    aspects: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    condition: Mapped[str | None] = mapped_column(String(32))
    final_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    listed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ebay_offer_id: Mapped[str | None] = mapped_column(String(64))
    ebay_listing_id: Mapped[str | None] = mapped_column(String(64))
    ebay_order_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
