import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from garage_ebay.models import Condition, Item, ItemStatus, Preferences, ResearchState, Role
from garage_ebay.services.categories import load_categories
from garage_ebay.services.photos import MAX_LABELS, photo_link
from garage_ebay.services.pricing import asking_price, payout_before_shipping, to_cents
from garage_ebay.services.specifics import DETAIL_LIMIT

Money = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Email = Annotated[str, Field(pattern=r"^\S+@\S+\.\S+$", max_length=320), AfterValidator(str.lower)]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Detail = Annotated[str, Field(min_length=1, max_length=DETAIL_LIMIT)]
Percent = Annotated[int, Field(ge=0, le=90)]
ManualStatus = Literal[
    ItemStatus.SCANNED,
    ItemStatus.READY,
    ItemStatus.LISTED,
    ItemStatus.SOLD,
    ItemStatus.SHIPPED,
    ItemStatus.ENDED,
    ItemStatus.FAILED,
    ItemStatus.ARCHIVED,
]


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MemberModel(FromRow):
    email: str
    role: Role


class MemberUpdate(MemberModel):
    email: Email


class ItemUpdate(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    description: str | None = None
    category_id: Annotated[str, Field(pattern=r"^\d{1,16}$")] | None = None
    brand: Detail | None = None
    item_type: Detail | None = None
    specifics: dict[str, Detail | None] = {}
    condition: Condition = Condition.NEW
    market_price: Money | None = None
    discount_percent: Percent | None = None
    final_price: Money | None = None


class StatusUpdate(BaseModel):
    status: ManualStatus


class UploadLink(BaseModel):
    id: uuid.UUID
    url: str
    fields: dict[str, str]


class NewBox(BaseModel):
    labels: Annotated[list[uuid.UUID], Field(max_length=MAX_LABELS)] = []
    product_name: ProductName | None = None


class NewPhoto(BaseModel):
    upload_id: uuid.UUID


class ResearchRequest(BaseModel):
    product_name: ProductName


class Comparable(BaseModel):
    title: str
    url: Annotated[str, Field(pattern=r"^https?://")]
    source: str
    total_price: Annotated[Decimal, Field(gt=0), AfterValidator(to_cents)]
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


class PriceRunRead(FromRow):
    id: uuid.UUID
    comparables: list[Comparable]
    reasoning: str | None
    market_price: Decimal | None


class PhotoRead(FromRow):
    id: uuid.UUID
    url: str = ""


class ItemSummary(FromRow):
    id: uuid.UUID
    sku: str
    status: ItemStatus
    research_state: ResearchState
    research_error: str | None
    research_at: datetime | None
    product_name: str | None
    title: str | None
    description: str | None
    category_id: str | None
    category: str | None = None
    brand: str | None
    item_type: str | None
    specifics: dict[str, str | None]
    condition: Condition
    market_price: Decimal | None
    discount_percent: int | None
    final_price: Decimal | None
    price: Decimal | None = None
    payout: Decimal | None = None
    photos: list[PhotoRead]
    created_at: datetime

    @classmethod
    def build(cls, item: Item, preferences: Preferences) -> Self:
        read = cls.model_validate(item)
        for photo in read.photos:
            photo.url = photo_link(photo.id)
        category = load_categories().get(item.category_id or "")
        read.category = category.path if category else None
        read.price = asking_price(item, preferences)
        if read.price is not None:
            read.payout = payout_before_shipping(read.price)
        return read


class ItemRead(ItemSummary):
    labels: list[str] = []
    price_runs: list[PriceRunRead]


class ExportRead(FromRow):
    id: uuid.UUID
    item_count: int
    starts_at: datetime | None
    created_at: datetime


class PreferencesModel(FromRow):
    discount_percent: Percent
