from typing import Annotated

from fastapi import APIRouter, Query, status
from fastapi.responses import JSONResponse

from garage_ebay.routes.deps import ItemDep, SessionDep, read_item
from garage_ebay.schemas import (
    DuplicateWarning,
    ItemIds,
    ItemRead,
    ItemSummary,
    ItemUpdate,
    ScanRequest,
    StatusUpdate,
)
from garage_ebay.services import items as item_service

router = APIRouter(prefix="/items", tags=["items"])


@router.post(
    "/scan",
    status_code=status.HTTP_201_CREATED,
    response_model=ItemRead,
    responses={status.HTTP_409_CONFLICT: {"model": DuplicateWarning}},
)
def scan(body: ScanRequest, session: SessionDep) -> ItemRead | JSONResponse:
    result = item_service.scan_item(session, body.upc, confirm_duplicate=body.confirm_duplicate)
    if result.item is None:
        warning = DuplicateWarning(
            message="An active item already has this barcode.",
            existing_items=[read_item(session, i) for i in result.duplicates],
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT, content=warning.model_dump(mode="json")
        )
    return read_item(session, result.item)


@router.get("", response_model=list[ItemSummary])
def list_items(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 500,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ItemSummary]:
    preferences = item_service.get_preferences(session)
    rows = item_service.list_items(session, limit=limit, offset=offset)
    return [ItemSummary.build(item, preferences) for item in rows]


@router.post("/approve", response_model=list[ItemRead])
def approve(body: ItemIds, session: SessionDep) -> list[ItemRead]:
    return [read_item(session, i) for i in item_service.approve_items(session, body.ids)]


@router.get("/{item_id}", response_model=ItemRead)
def get_item(item: ItemDep, session: SessionDep) -> ItemRead:
    return read_item(session, item)


@router.patch("/{item_id}", response_model=ItemRead)
def update_item(item: ItemDep, body: ItemUpdate, session: SessionDep) -> ItemRead:
    item_service.update_item(session, item, body.model_dump(exclude_unset=True))
    return read_item(session, item)


@router.post("/{item_id}/status", response_model=ItemRead)
def set_status(item: ItemDep, body: StatusUpdate, session: SessionDep) -> ItemRead:
    item_service.set_status(session, item, body.status)
    return read_item(session, item)
