import uuid
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from garage_ebay.db import get_session
from garage_ebay.models import Item
from garage_ebay.schemas import ItemRead
from garage_ebay.services import items as item_service

SessionDep = Annotated[Session, Depends(get_session, scope="function")]


def find_item(item_id: uuid.UUID, session: SessionDep) -> Item:
    item = item_service.get_item(session, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


ItemDep = Annotated[Item, Depends(find_item)]


def read_item(session: Session, item: Item) -> ItemRead:
    return ItemRead.build(item, item_service.get_preferences(session))
