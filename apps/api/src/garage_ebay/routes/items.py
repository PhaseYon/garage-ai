from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from garage_ebay.routes.deps import ItemDep, SessionDep, read_item, read_upload
from garage_ebay.schemas import (
    ItemRead,
    ItemSummary,
    ItemUpdate,
    ProductName,
    StatusUpdate,
)
from garage_ebay.services import items as item_service
from garage_ebay.services.photos import MAX_LABELS, add_box

router = APIRouter(prefix="/items", tags=["items"])


@router.post("/scan", status_code=201)
def scan(
    session: SessionDep,
    label: Annotated[list[UploadFile], File(max_length=MAX_LABELS, default_factory=list)],
    product_name: Annotated[ProductName | None, Form()] = None,
) -> ItemRead:
    if not label and not product_name:
        raise HTTPException(422, "Add a photo of the label or type the product name.")
    return read_item(session, add_box(session, [read_upload(file) for file in label], product_name))


@router.get("")
def list_items(session: SessionDep) -> list[ItemSummary]:
    preferences = item_service.get_preferences(session)
    return [ItemSummary.build(item, preferences) for item in item_service.list_items(session)]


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
