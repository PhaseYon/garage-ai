"""Request and response shapes for the API (Pydantic models).

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
API, request, response. The web app (and later the phone app) talks to this server over
HTTP. It sends a request, e.g. POST /items/scan with the body {"upc": "012345678905"},
and gets back a response: a status code plus a body, e.g. 201 and the new item.

JSON. The text format both sides use: {"key": value}. It only has text, numbers,
true/false, null, lists and objects, so ids, dates and money travel as text ("24.99").

Schema. A description of what a request or response must look like: which fields, their
types, which are required. ScanRequest says "upc (text), plus an optional
confirm_duplicate (true/false)".

Validation. Checking incoming data against the schema before any of our code uses it. Bad
input gets a 422 ("unprocessable") reply naming the wrong field, e.g. a barcode with a
wrong check digit, and never reaches the database.

Serialization. Converting Python objects to JSON for the response. ItemRead turns a
database Item into JSON containing only the fields we chose.

Schemas vs models. models.py describes the database; this file describes the API.
Keeping them apart hides internal columns (sku, eBay ids) and lets the database change
without breaking the apps that read the API.
"""

import uuid
# What: Python's UUID type.
# Used for: the id field's type in responses.
# Why: Pydantic then checks it's a real UUID and sends it as text in JSON.

from datetime import datetime
# What: Python's date-and-time type.
# Used for: created_at / updated_at in responses.
# Why: Pydantic sends it as standard ISO text, e.g. "2026-12-02T01:06:28Z".

from decimal import Decimal
# What: Python's exact decimal type.
# Used for: final_price in responses.
# Why: keeps cents exact; JSON gets it as a string ("24.99"), so nothing rounds it.

from pydantic import BaseModel, ConfigDict, field_validator
# What: Pydantic's building blocks.
# Used for: BaseModel = parent of every schema. ConfigDict = per-schema settings.
#   field_validator = attach a custom check to one field.
# Why: Pydantic validates incoming JSON and rejects bad input before our code runs.

from garage_ebay.models import ItemStatus, MatchState, PriceState, Strategy
# What: the status enums from models.py.
# Used for: the types of the state fields in ItemRead.
# Why: the API can then only ever show states that exist in the database.

from garage_ebay.services.items import is_valid_barcode
# What: the barcode check-digit rule.
# Used for: ScanRequest's validator below.
# Why: one rule, defined once in services, used wherever a barcode comes in.


class ScanRequest(BaseModel):
    # What: the JSON body of POST /items/scan.
    # Used for: {"upc": "012345678905", "confirm_duplicate": false}.
    # Why: FastAPI parses and checks the body against this before the endpoint runs.
    # Syntax: `field: type = value` -> optional field with a default; no `= value` -> required.
    """Body of POST /items/scan."""

    upc: str
    confirm_duplicate: bool = False
    # What: "save it even though an active item has this barcode".
    # Used for: the app's "Add another" button after a duplicate warning.
    # Why: defaults to False, so the safe choice (warn) happens unless you confirm.

    @field_validator("upc")
    @classmethod
    def check_barcode(cls, value: str) -> str:
        # What: a custom check on the upc field.
        # Used for: rejecting bad barcodes, e.g. "012345678904" -> 422 with a message.
        # Why: runs before the endpoint, so a bad barcode never reaches the database.
        # Syntax: @field_validator("upc") ties it to that field. @classmethod is required by
        #   Pydantic. Raising ValueError -> 422; the returned value replaces the input.
        value = value.strip()  # scanners and copy-paste can add spaces or newlines
        if not is_valid_barcode(value):
            raise ValueError("must be a 12-digit UPC-A or 13-digit EAN-13 with a valid check digit")
        return value  # the trimmed barcode is what the endpoint receives


class ItemRead(BaseModel):
    # What: an item as the API returns it.
    # Used for: the response of every /items endpoint.
    # Why: lists only the fields clients need; internal ones (sku, eBay ids) stay hidden.
    """An item as the API returns it."""

    model_config = ConfigDict(from_attributes=True)
    # What: lets this schema be built straight from a database Item.
    # Used for: ItemRead.model_validate(item) in the routes.
    # Why: without it, Pydantic only accepts dictionaries, not objects.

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


class DuplicateWarning(BaseModel):
    # What: the 409 response body when a barcode is already on an active item.
    # Used for: {"message": "...", "existing_items": [...]} -> the app shows which box.
    # Why: returning the existing items lets you decide "duplicate scan" vs "another box".
    """Returned with 409 when the barcode is already on an active item."""

    message: str
    existing_items: list[ItemRead]
