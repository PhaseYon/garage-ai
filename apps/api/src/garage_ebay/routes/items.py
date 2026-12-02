"""Item endpoints. Thin: they check input, call the service and shape the response."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from garage_ebay.db import get_session
from garage_ebay.schemas import DuplicateWarning, ItemRead, ScanRequest
from garage_ebay.services import items as item_service

router = APIRouter(prefix="/items", tags=["items"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post(
    "/scan",
    status_code=status.HTTP_201_CREATED,
    response_model=ItemRead,
    responses={status.HTTP_409_CONFLICT: {"model": DuplicateWarning}},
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
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT, content=warning.model_dump(mode="json")
        )
    return ItemRead.model_validate(result.item)


@router.get("", response_model=list[ItemRead])
def list_items(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ItemRead]:
    """Items, newest first."""
    rows = item_service.list_items(session, limit=limit, offset=offset)
    return [ItemRead.model_validate(i) for i in rows]


@router.get("/{item_id}", response_model=ItemRead)
def get_item(item_id: uuid.UUID, session: SessionDep) -> ItemRead:
    item = item_service.get_item(session, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return ItemRead.model_validate(item)
