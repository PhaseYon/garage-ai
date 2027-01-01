import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    ARRAY,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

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
    READY = "ready"
    EXPORTED = "exported"
    LISTED = "listed"
    SOLD = "sold"
    SHIPPED = "shipped"
    ENDED = "ended"
    FAILED = "failed"


class ResearchState(enum.StrEnum):
    PENDING = "pending"
    WAITING = "waiting"
    RUNNING = "running"
    READY = "ready"
    LOW_CONFIDENCE = "low_confidence"
    NEEDS_NAME = "needs_name"
    FAILED = "failed"


class Condition(enum.StrEnum):
    NEW = "new"
    OPEN_BOX = "open_box"
    USED = "used"
    FOR_PARTS = "for_parts"


def _enum_column[E: enum.StrEnum](enum_cls: type[E], name: str) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [m.value for m in members],
    )


EDITABLE = {ItemStatus.SCANNED, ItemStatus.READY, ItemStatus.FAILED, ItemStatus.ENDED}


class Garage(Base):
    __tablename__ = "garages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    name: Mapped[str] = mapped_column(String(60))
    ships_from: Mapped[str] = mapped_column(String(100), default="")
    discount_percent: Mapped[int] = mapped_column(default=20)
    monthly_goal: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    last_number: Mapped[int] = mapped_column(default=0)
    last_batch: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        Index(
            "uq_items_garage_id",
            "garage_id",
            "number",
            unique=True,
            postgresql_where=text("retry_of_id IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    garage_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("garages.id"))
    retry_of_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("items.id"), index=True)
    number: Mapped[int]
    shelf: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[ItemStatus] = mapped_column(
        _enum_column(ItemStatus, "item_status"), default=ItemStatus.SCANNED
    )
    research_state: Mapped[ResearchState] = mapped_column(
        _enum_column(ResearchState, "research_state"), default=ResearchState.PENDING
    )
    research_error: Mapped[str | None] = mapped_column(Text)
    research_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    research_tries: Mapped[int] = mapped_column(default=0, server_default="0")
    research_findings: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    label_count: Mapped[int] = mapped_column(default=0, server_default="0")
    label_read: Mapped[bool] = mapped_column(default=False, server_default="false")
    product_name: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[str | None] = mapped_column(String(16))
    brand: Mapped[str | None] = mapped_column(String(65))
    item_type: Mapped[str | None] = mapped_column(String(65))
    specifics: Mapped[dict[str, str | None]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )
    condition: Mapped[Condition] = mapped_column(
        _enum_column(Condition, "condition"), default=Condition.NEW
    )
    weight_pounds: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    length_inches: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    width_inches: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    height_inches: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    size_source: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    market_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    discount_percent: Mapped[int | None]
    final_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    exported_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    sold_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    shipping_cost: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    export_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("exports.id"), index=True)
    listed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    garage: Mapped[Garage] = relationship()
    export: Mapped[Export | None] = relationship()
    photos: Mapped[list[Photo]] = relationship(order_by="Photo.id")
    price_runs: Mapped[list[PriceRun]] = relationship(order_by="PriceRun.id")
    latest_retry: Mapped[Item | None] = relationship(uselist=False)

    @property
    def sku(self) -> str:
        return f"GE-{self.number}"

    @property
    def is_editable(self) -> bool:
        return self.status in EDITABLE


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("items.id"), index=True)


class PriceRun(Base):
    __tablename__ = "price_runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("items.id"), index=True)
    comparables: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    reasoning: Mapped[str | None] = mapped_column(Text)
    market_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Export(Base):
    __tablename__ = "exports"
    __table_args__ = (UniqueConstraint("garage_id", "batch"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
    garage_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("garages.id"), index=True)
    batch: Mapped[int]
    item_count: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CategoryFields(Base):
    __tablename__ = "category_fields"

    category_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    required: Mapped[list[str]] = mapped_column(ARRAY(Text))
    suggestions: Mapped[dict[str, list[str]]] = mapped_column(JSONB)


class SiteLimit(Base):
    __tablename__ = "site_limits"

    site: Mapped[str] = mapped_column(String(32), primary_key=True)
    sent_at: Mapped[list[datetime]] = mapped_column(
        ARRAY(DateTime(timezone=True)), default=list, server_default="{}"
    )
    paused_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    month_used_up: Mapped[bool] = mapped_column(default=False, server_default="false")


class RateLimit(Base):
    __tablename__ = "rate_limits"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    used: Mapped[int]
    resets_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Role(enum.StrEnum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class Member(Base):
    __tablename__ = "members"

    garage_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("garages.id"), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), primary_key=True, index=True)
    role: Mapped[Role] = mapped_column(_enum_column(Role, "role"))
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    garage: Mapped[Garage] = relationship()


class Span(Base):
    __tablename__ = "spans"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(32), index=True)
    parent_id: Mapped[str | None] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB)
