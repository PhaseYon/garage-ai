"""Item endpoints. Thin: they check input, call the service and shape the response.

FastAPI reads each function's parameters to know where data comes from: a Pydantic
model is the JSON body, `{item_id}` in the path is a path parameter, and anything
else is a query parameter (?limit=10).
"""

import uuid  # path parameter type; FastAPI rejects malformed ids with 422
from typing import Annotated  # attaches extra info (dependency, limits) to a type

# APIRouter: a group of endpoints. Depends: inject a value (the DB session).
# HTTPException: reply with an error code. Query: limits for ?param=. status: named codes.
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse  # send a response with a custom status code
from sqlalchemy.orm import Session  # database session type

from garage_ebay.db import get_session
from garage_ebay.schemas import DuplicateWarning, ItemRead, ScanRequest
from garage_ebay.services import items as item_service

# Every route below is under /items and grouped as "items" on the /docs page
router = APIRouter(prefix="/items", tags=["items"])

# Shorthand: a parameter typed SessionDep gets a fresh database session per request,
# from get_session. Tests swap get_session out for a test database.
SessionDep = Annotated[Session, Depends(get_session)]


@router.post(
    "/scan",
    status_code=status.HTTP_201_CREATED,  # 201 = something was created
    response_model=ItemRead,  # filters and documents the success response
    responses={status.HTTP_409_CONFLICT: {"model": DuplicateWarning}},  # documents the 409
)
def scan(body: ScanRequest, session: SessionDep) -> ItemRead | JSONResponse:
    """Save a scanned box.

    If an active item already has this barcode, nothing is saved and you get 409 with
    the existing items. Send the scan again with `confirm_duplicate: true` to save it.
    """
    result = item_service.scan_item(session, body.upc, confirm_duplicate=body.confirm_duplicate)
    if result.item is None:
        warning = DuplicateWarning(
            message="An active item already has this barcode.",
            existing_items=[ItemRead.model_validate(i) for i in result.duplicates],
        )
        # A direct JSONResponse because this reply isn't the success shape.
        # mode="json" turns ids, dates and decimals into JSON-safe strings.
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT, content=warning.model_dump(mode="json")
        )
    return ItemRead.model_validate(result.item)  # database Item -> API shape


@router.get("", response_model=list[ItemRead])  # "" = the prefix itself: GET /items
def list_items(
    session: SessionDep,
    # Defaults and allowed ranges; out-of-range values get 422 automatically
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ItemRead]:
    """Items, newest first."""
    rows = item_service.list_items(session, limit=limit, offset=offset)
    return [ItemRead.model_validate(i) for i in rows]


@router.get("/{item_id}", response_model=ItemRead)
def get_item(item_id: uuid.UUID, session: SessionDep) -> ItemRead:
    """One item by id."""
    item = item_service.get_item(session, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return ItemRead.model_validate(item)
