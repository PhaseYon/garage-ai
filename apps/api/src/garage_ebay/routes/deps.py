import uuid
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from garage_ebay.db import get_session
from garage_ebay.models import Base, Item
from garage_ebay.schemas import ItemRead
from garage_ebay.services.items import get_preferences
from garage_ebay.services.photos import label_links

SessionDep = Annotated[Session, Depends(get_session, scope="function")]


def find[Row: Base](session: Session, model: type[Row], row_id: uuid.UUID) -> Row:
    row = session.get(model, row_id)
    if row is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return row


def find_item(item_id: uuid.UUID, session: SessionDep) -> Item:
    return find(session, Item, item_id)


ItemDep = Annotated[Item, Depends(find_item)]


def read_item(session: Session, item: Item) -> ItemRead:
    read = ItemRead.build(item, get_preferences(session))
    read.labels = label_links(item)
    return read
