import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from garage_ebay.models import Condition, Item, ItemStatus, Preferences, ResearchState
from garage_ebay.services.items import is_valid_barcode
from garage_ebay.services.pricing import asking_price, payout_before_shipping

Money = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Percent = Annotated[int, Field(ge=0, le=90)]
ManualStatus = Literal[
    ItemStatus.LISTED,
    ItemStatus.SOLD,
    ItemStatus.SHIPPED,
    ItemStatus.ENDED,
    ItemStatus.FAILED,
    ItemStatus.ARCHIVED,
]


class ScanRequest(BaseModel):
    upc: str
    confirm_duplicate: bool = False

    @field_validator("upc")
    @classmethod
    def check_barcode(cls, value: str) -> str:
        value = value.strip()
        if not is_valid_barcode(value):
            raise ValueError("must be a 12-digit UPC-A or 13-digit EAN-13 with a valid check digit")
        return value


class ItemUpdate(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    description: str | None = None
    category_id: Annotated[str, Field(pattern=r"^\d{1,16}$")] | None = None
    condition: Condition = Condition.NEW
    market_price: Money | None = None
    discount_percent: Percent | None = None
    final_price: Money | None = None


class StatusUpdate(BaseModel):
    status: ManualStatus


class ItemIds(BaseModel):
    ids: Annotated[list[uuid.UUID], Field(min_length=1)]


class ResearchRequest(BaseModel):
    hint: Annotated[str, Field(max_length=500)] | None = None
    product_name: Annotated[str, Field(min_length=1, max_length=200)] | None = None


class Comparable(BaseModel):
    title: str
    url: Annotated[str, Field(pattern=r"^https?://")]
    source: str
    total_price: Annotated[Decimal, Field(gt=0)]
    sold_on: date | None = None
    condition: str | None = None
    used: bool = True
    reason: str = ""


class Findings(BaseModel):
    product: str
    search: str
    condition: Condition
    comparables: list[Comparable] = []
    checked: int = 0
    has_recent: bool = False
    has_older: bool = False
    live_total: int | None = None


class PriceRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hint: str | None
    comparables: list[Comparable]
    reasoning: str | None
    market_price: Decimal | None
    created_at: datetime


class PhotoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID


class ItemSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku: str
    upc: str
    status: ItemStatus
    research_state: ResearchState
    research_error: str | None
    research_at: datetime | None
    product_name: str | None
    title: str | None
    description: str | None
    category_id: str | None
    condition: Condition
    market_price: Decimal | None
    discount_percent: int | None
    final_price: Decimal | None
    price: Decimal | None = None
    payout: Decimal | None = None
    export_id: uuid.UUID | None
    photos: list[PhotoRead]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def build(cls, item: Item, preferences: Preferences) -> Self:
        read = cls.model_validate(item)
        read.price = asking_price(item, preferences)
        if read.price is not None:
            read.payout = payout_before_shipping(read.price)
        return read


class ItemRead(ItemSummary):
    price_runs: list[PriceRunRead]


class DuplicateWarning(BaseModel):
    message: str
    existing_items: list[ItemRead]


class ExportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    item_count: int
    created_at: datetime


class Category(BaseModel):
    id: str
    path: str


class PreferencesModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    discount_percent: Percent
