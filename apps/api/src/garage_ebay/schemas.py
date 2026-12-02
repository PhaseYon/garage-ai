"""Request and response shapes for the API (Pydantic models).

Models here are separate from the database models on purpose: the API only shows the
fields we choose, and the database can change without changing what clients receive.
Pydantic checks incoming JSON against these shapes and FastAPI shows them on /docs.
"""

import uuid  # id field type
from datetime import datetime  # timestamp field type
from decimal import Decimal  # money field type (exact, never float)

# BaseModel: parent of every schema. ConfigDict: per-model settings.
# field_validator: attach a custom check to one field.
from pydantic import BaseModel, ConfigDict, field_validator

# The same enums the database uses, so the API can only ever show valid states
from garage_ebay.models import ItemStatus, MatchState, PriceState, Strategy
from garage_ebay.services.items import is_valid_barcode  # check-digit rule


class ScanRequest(BaseModel):
    """Body of POST /items/scan."""

    upc: str
    # Set to true to save the scan even though an active item has the same barcode
    confirm_duplicate: bool = False

    # Runs automatically when a request arrives, before the endpoint code. Raising
    # ValueError makes FastAPI reply 422 with this message; nothing reaches the database.
    @field_validator("upc")
    @classmethod
    def check_barcode(cls, value: str) -> str:
        value = value.strip()  # scanners and copy-paste can add spaces or newlines
        if not is_valid_barcode(value):
            raise ValueError("must be a 12-digit UPC-A or 13-digit EAN-13 with a valid check digit")
        return value  # the returned value replaces the original: the trimmed barcode


class ItemRead(BaseModel):
    """An item as the API returns it."""

    # from_attributes: can be built straight from a database Item (reads its attributes)
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    upc: str
    status: ItemStatus
    match_state: MatchState
    price_state: PriceState
    strategy: Strategy | None  # None = account default
    title: str | None
    condition: str | None
    final_price: Decimal | None  # sent as a string in JSON, e.g. "24.99", to keep cents exact
    created_at: datetime
    updated_at: datetime


class DuplicateWarning(BaseModel):
    """Returned with 409 when the barcode is already on an active item."""

    message: str
    existing_items: list[ItemRead]  # so the app can show which box you already have
