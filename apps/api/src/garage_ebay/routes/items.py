from fastapi import APIRouter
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
    status_code=201,
    response_model=ItemRead,
    responses={409: {"model": DuplicateWarning}},
)
def scan(body: ScanRequest, session: SessionDep) -> ItemRead | JSONResponse:
    if not body.confirm_duplicate and (found := item_service.find_active(session, body.upc)):
        warning = DuplicateWarning(existing_items=[read_item(session, item) for item in found])
        return JSONResponse(warning.model_dump(mode="json"), 409)
    return read_item(session, item_service.add_item(session, body.upc, body.condition))


@router.get("")
def list_items(session: SessionDep) -> list[ItemSummary]:
    preferences = item_service.get_preferences(session)
    return [ItemSummary.build(item, preferences) for item in item_service.list_items(session)]


@router.post("/approve")
def approve(body: ItemIds, session: SessionDep) -> list[ItemRead]:
    return [read_item(session, item) for item in item_service.approve_items(session, body.ids)]


@router.get("/{item_id}")
def get_item(item: ItemDep, session: SessionDep) -> ItemRead:
    return read_item(session, item)


@router.patch("/{item_id}")
def update_item(item: ItemDep, body: ItemUpdate, session: SessionDep) -> ItemRead:
    item_service.update_item(session, item, body.model_dump(exclude_unset=True))
    return read_item(session, item)


@router.post("/{item_id}/status")
def set_status(item: ItemDep, body: StatusUpdate, session: SessionDep) -> ItemRead:
    item_service.set_status(session, item, body.status)
    return read_item(session, item)
