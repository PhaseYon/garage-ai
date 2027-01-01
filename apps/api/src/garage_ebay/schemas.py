import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from garage_ebay.models import Condition, Item, ItemStatus, ResearchState, Role
from garage_ebay.services.categories import load_categories
from garage_ebay.services.items import find_missing
from garage_ebay.services.photos import MAX_LABELS, photo_link
from garage_ebay.services.pricing import asking_price, payout, to_cents
from garage_ebay.services.shipping import estimate_shipping
from garage_ebay.services.specifics import DETAIL_LIMIT

EARLIEST = datetime(2000, 1, 1, tzinfo=UTC)


def check_moment(moment: datetime) -> datetime:
    if not EARLIEST <= moment <= datetime.now(UTC) + timedelta(days=1):
        raise ValueError("This day can't be right.")
    return moment


Money = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Measure = Annotated[Decimal, Field(gt=0, le=999, max_digits=6, decimal_places=2)]
Email = Annotated[str, Field(pattern=r"^\S+@\S+\.\S+$", max_length=320), AfterValidator(str.lower)]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Detail = Annotated[str, Field(min_length=1, max_length=DETAIL_LIMIT)]
Percent = Annotated[int, Field(ge=0, le=90)]
Shelf = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
GarageName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Town = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
Boxes = Annotated[list[uuid.UUID], Field(min_length=1, max_length=2_000)]
Moment = Annotated[
    AwareDatetime,
    Field(default_factory=lambda: datetime.now(UTC)),
    AfterValidator(check_moment),
]


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MemberRead(FromRow):
    email: str
    role: Role
    joined_at: datetime | None


class MemberUpdate(BaseModel):
    email: Email
    role: Role
    invite: bool = False


class Invited(BaseModel):
    emailed: bool | None = None


class GarageRead(FromRow):
    id: uuid.UUID
    name: str
    ships_from: str
    discount_percent: int
    monthly_goal: Decimal | None


class GarageUpdate(BaseModel):
    name: GarageName = ""
    ships_from: Town = ""
    discount_percent: Percent = 0
    monthly_goal: Money | None = None


class NewGarage(BaseModel):
    name: GarageName
    email: Email | None = None


class MyGarage(FromRow):
    role: Role
    garage: GarageRead


class Me(BaseModel):
    email: str
    has_logins: bool
    starts_garages: bool
    goes_live: bool
    garages: list[MyGarage]


class ItemUpdate(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    description: str | None = None
    category_id: Annotated[str, Field(pattern=r"^\d{1,16}$")] | None = None
    brand: Detail | None = None
    item_type: Detail | None = None
    specifics: dict[str, Detail | None] = {}
    condition: Condition = Condition.NEW
    weight_pounds: Measure | None = None
    length_inches: Measure | None = None
    width_inches: Measure | None = None
    height_inches: Measure | None = None
    market_price: Money | None = None
    discount_percent: Percent | None = None
    final_price: Money | None = None
    shelf: Shelf | None = None
    sold_price: Money | None = None
    shipping_cost: Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)] | None = None
    listed_at: Moment
    sold_at: Moment
    shipped_at: Moment


class StatusUpdate(BaseModel):
    ids: Boxes
    status: ItemStatus


class ArchiveUpdate(BaseModel):
    ids: Boxes
    archived: bool


class DeleteBoxes(BaseModel):
    ids: Boxes


class NewExport(BaseModel):
    ids: Boxes


class UploadLink(BaseModel):
    id: uuid.UUID
    url: str
    fields: dict[str, str]


class NewBox(BaseModel):
    id: uuid.UUID | None = None
    labels: Annotated[list[uuid.UUID], Field(max_length=MAX_LABELS)] = []
    product_name: ProductName | None = None
    shelf: Shelf | None = None


class NewLabels(BaseModel):
    labels: Annotated[list[uuid.UUID], Field(min_length=1, max_length=MAX_LABELS)]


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
    has_web: bool = False


class PriceRunRead(FromRow):
    id: uuid.UUID
    comparables: list[Comparable]
    reasoning: str | None
    market_price: Decimal | None


class SizeSource(BaseModel):
    url: str
    is_exact: bool


class PhotoRead(FromRow):
    id: uuid.UUID
    url: str = ""


class ExportTimes(FromRow):
    id: uuid.UUID
    starts_at: datetime | None
    created_at: datetime


class ExportRead(ExportTimes):
    batch: int
    item_count: int


class ItemSummary(FromRow):
    id: uuid.UUID
    number: int
    sku: str
    status: ItemStatus
    research_state: ResearchState
    research_error: str | None
    research_at: datetime | None
    product_name: str | None
    title: str | None
    category: str | None = None
    brand: str | None
    shelf: str | None
    missing: list[str] = []
    price: Decimal | None = None
    payout: Decimal | None = None
    sold_price: Decimal | None
    shipping_cost: Decimal | None
    shipping_estimate: Decimal | None = None
    photos: list[PhotoRead]
    export: ExportTimes | None
    created_at: datetime
    listed_at: datetime | None
    sold_at: datetime | None
    shipped_at: datetime | None
    archived_at: datetime | None

    @classmethod
    def build(cls, item: Item) -> Self:
        read = cls.model_validate(item)
        for photo in read.photos:
            photo.url = photo_link(photo.id)
        category = load_categories().get(item.category_id or "")
        read.category = category.path if category else None
        read.missing = find_missing(item)
        read.price = asking_price(item)
        read.shipping_estimate = estimate_shipping(item)
        read.payout = payout(item)
        return read


class ItemRead(ItemSummary):
    description: str | None
    category_id: str | None
    item_type: str | None
    specifics: dict[str, str | None]
    condition: Condition
    weight_pounds: Decimal | None
    length_inches: Decimal | None
    width_inches: Decimal | None
    height_inches: Decimal | None
    size_source: SizeSource | None
    market_price: Decimal | None
    discount_percent: int | None
    final_price: Decimal | None
    labels: list[str] = []
    price_runs: list[PriceRunRead]
    retry: ItemRead | None = None
