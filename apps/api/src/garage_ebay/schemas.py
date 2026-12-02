"""Request and response shapes for the API."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator

from garage_ebay.models import ItemStatus, MatchState, PriceState, Strategy
from garage_ebay.services.items import is_valid_barcode


class ScanRequest(BaseModel):
    upc: str
    # Set to true to save the scan even though an active item has the same barcode
    confirm_duplicate: bool = False

    @field_validator("upc")
    @classmethod
    def check_barcode(cls, value: str) -> str:
        value = value.strip()
        if not is_valid_barcode(value):
            raise ValueError("must be a 12-digit UPC-A or 13-digit EAN-13 with a valid check digit")
        return value


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    upc: str
    status: ItemStatus
    match_state: MatchState
    price_state: PriceState
    strategy: Strategy | None
    title: str | None
    condition: str | None
    final_price: Decimal | None
    created_at: datetime
    updated_at: datetime


class DuplicateWarning(BaseModel):
    """Returned with 409 when the barcode is already on an active item."""

    message: str
    existing_items: list[ItemRead]
