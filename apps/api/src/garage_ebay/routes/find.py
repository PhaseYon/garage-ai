import uuid
from collections.abc import Collection, Sequence
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from garage_ebay.models import Export, Garage, Item
from garage_ebay.routes.access import GarageDep
from garage_ebay.routes.deps import SessionDep
from garage_ebay.schemas import ItemRead
from garage_ebay.services.items import in_garage
from garage_ebay.services.photos import label_links


def find_items(session: Session, garage: Garage, ids: Collection[uuid.UUID]) -> Sequence[Item]:
    items = session.scalars(
        select(Item)
        .where(*in_garage(garage), Item.id.in_(ids))
        .options(selectinload(Item.photos))
        .order_by(Item.number)
        .with_for_update()
    ).all()
    if len(items) < len(set(ids)):
        raise HTTPException(404, "Item not found")
    return items


def find_item(item_id: uuid.UUID, garage: GarageDep, session: SessionDep) -> Item:
    item = session.get(Item, item_id)
    if item is None or item.garage_id != garage.id or item.retry_of_id:
        raise HTTPException(404, "Item not found")
    return item


def find_export(export_id: uuid.UUID, garage: GarageDep, session: SessionDep) -> Export:
    export = session.get(Export, export_id)
    if export is None or export.garage_id != garage.id:
        raise HTTPException(404, "Export not found")
    return export


ItemDep = Annotated[Item, Depends(find_item)]
ExportDep = Annotated[Export, Depends(find_export)]


def read_item(item: Item) -> ItemRead:
    read = ItemRead.build(item)
    read.labels = label_links(item)
    if item.latest_retry:
        read.retry = ItemRead.build(item.latest_retry)
    return read
