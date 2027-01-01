import uuid
from collections.abc import Collection

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy.orm import Session

from garage_ebay.models import Garage, Item
from garage_ebay.routes.access import GarageDep
from garage_ebay.routes.deps import SessionDep
from garage_ebay.routes.find import ItemDep, find_items, read_item
from garage_ebay.schemas import (
    ArchiveUpdate,
    DeleteBoxes,
    ItemRead,
    ItemSummary,
    ItemUpdate,
    NewBox,
    StatusUpdate,
)
from garage_ebay.services import items as item_service
from garage_ebay.services.limits import SCANS
from garage_ebay.services.photos import add_box, delete_items

router = APIRouter(prefix="/items", tags=["items"])


def summarize(
    session: Session, garage: Garage, ids: Collection[uuid.UUID] | None = None
) -> list[ItemSummary]:
    items = item_service.list_items(session, garage, ids)
    return [ItemSummary.build(item) for item in items]


@router.post("/scan", status_code=201)
def scan(body: NewBox, garage: GarageDep, session: SessionDep) -> ItemRead:
    if not body.labels and not body.product_name:
        raise HTTPException(422, "Add a photo of the label or type the product name.")
    if body.id and (saved := session.get(Item, body.id)):
        if saved.garage_id != garage.id:
            raise HTTPException(409, "Scan this box again.")
        return read_item(saved)
    SCANS.spend(session, garage.id)
    item = add_box(
        session,
        garage,
        body.labels,
        body.id,
        product_name=body.product_name,
        shelf=body.shelf,
    )
    return read_item(item)


@router.get("", response_model=list[ItemSummary])
def list_boxes(
    request: Request, response: Response, garage: GarageDep, session: SessionDep
) -> Response | list[ItemSummary]:
    headers = {
        "ETag": item_service.list_version(session, garage),
        "Cache-Control": "private, no-cache",
    }
    if request.headers.get("If-None-Match", "").removeprefix("W/") == headers["ETag"]:
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return summarize(session, garage)


@router.post("/status")
def move(body: StatusUpdate, garage: GarageDep, session: SessionDep) -> list[ItemSummary]:
    item_service.move_items(session, find_items(session, garage, body.ids), body.status)
    return summarize(session, garage, body.ids)


@router.post("/archive")
def archive(body: ArchiveUpdate, garage: GarageDep, session: SessionDep) -> list[ItemSummary]:
    item_service.archive_items(session, find_items(session, garage, body.ids), body.archived)
    return summarize(session, garage, body.ids)


@router.post("/delete", status_code=204)
def delete(body: DeleteBoxes, garage: GarageDep, session: SessionDep) -> None:
    delete_items(session, find_items(session, garage, body.ids))


@router.get("/{item_id}")
def get_item(item: ItemDep) -> ItemRead:
    return read_item(item)


@router.patch("/{item_id}")
def update_item(item: ItemDep, body: ItemUpdate, session: SessionDep) -> ItemRead:
    item_service.update_item(session, item, body.model_dump(exclude_unset=True))
    return read_item(item)
