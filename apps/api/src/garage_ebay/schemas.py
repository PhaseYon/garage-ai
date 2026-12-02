"""Request and response shapes for the API (Pydantic models).

Models here are separate from the database models on purpose: the API only shows the
fields we choose, and the database can change without changing what clients receive.
Pydantic checks incoming JSON against these shapes and FastAPI shows them on /docs.
"""

# What: Python's UUID type.
# Used for: the id field's type in responses.
# Why: Pydantic then checks it's a real UUID and sends it as text in JSON.
import uuid

# What: Python's date-and-time type.
# Used for: created_at / updated_at in responses.
# Why: Pydantic sends it as standard ISO text, e.g. "2026-12-02T01:06:28Z".
from datetime import datetime

# What: Python's exact decimal type.
# Used for: final_price in responses.
# Why: keeps cents exact; JSON gets it as a string ("24.99"), so nothing rounds it.
from decimal import Decimal

# What: Pydantic's building blocks.
# Used for: BaseModel = parent of every schema. ConfigDict = per-schema settings.
#   field_validator = attach a custom check to one field.
# Why: Pydantic validates incoming JSON and rejects bad input before our code runs.
from pydantic import BaseModel, ConfigDict, field_validator

# What: the status enums from models.py.
# Used for: the types of the state fields in ItemRead.
# Why: the API can then only ever show states that exist in the database.
from garage_ebay.models import ItemStatus, MatchState, PriceState, Strategy

# What: the barcode check-digit rule.
# Used for: ScanRequest's validator below.
# Why: one rule, defined once in services, used wherever a barcode comes in.
from garage_ebay.services.items import is_valid_barcode


# What: the JSON body of POST /items/scan.
# Used for: {"upc": "012345678905", "confirm_duplicate": false}.
# Why: FastAPI parses and checks the body against this before the endpoint runs.
# Syntax: `field: type = value` -> optional field with a default; no `= value` -> required.
class ScanRequest(BaseModel):
    """Body of POST /items/scan."""

    upc: str
    # What: "save it even though an active item has this barcode".
    # Used for: the app's "Add another" button after a duplicate warning.
    # Why: defaults to False, so the safe choice (warn) happens unless you confirm.
    confirm_duplicate: bool = False

    # What: a custom check on the upc field.
    # Used for: rejecting bad barcodes, e.g. "012345678904" -> 422 with a message.
    # Why: runs before the endpoint, so a bad barcode never reaches the database.
    # Syntax: @field_validator("upc") ties it to that field. @classmethod is required by
    #   Pydantic. Raising ValueError -> 422; the returned value replaces the input.
    @field_validator("upc")
    @classmethod
    def check_barcode(cls, value: str) -> str:
        value = value.strip()  # scanners and copy-paste can add spaces or newlines
        if not is_valid_barcode(value):
            raise ValueError("must be a 12-digit UPC-A or 13-digit EAN-13 with a valid check digit")
        return value  # the trimmed barcode is what the endpoint receives


# What: an item as the API returns it.
# Used for: the response of every /items endpoint.
# Why: lists only the fields clients need; internal ones (sku, eBay ids) stay hidden.
class ItemRead(BaseModel):
    """An item as the API returns it."""

    # What: lets this schema be built straight from a database Item.
    # Used for: ItemRead.model_validate(item) in the routes.
    # Why: without it, Pydantic only accepts dictionaries, not objects.
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    upc: str
    status: ItemStatus
    match_state: MatchState
    price_state: PriceState
    strategy: Strategy | None  # None = use the account default
    title: str | None
    condition: str | None
    final_price: Decimal | None  # JSON: "24.99" (a string, to keep cents exact)
    created_at: datetime
    updated_at: datetime


# What: the 409 response body when a barcode is already on an active item.
# Used for: {"message": "...", "existing_items": [...]} -> the app shows which box.
# Why: returning the existing items lets you decide "duplicate scan" vs "another box".
class DuplicateWarning(BaseModel):
    """Returned with 409 when the barcode is already on an active item."""

    message: str
    existing_items: list[ItemRead]
