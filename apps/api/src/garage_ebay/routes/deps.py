import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from garage_ebay.db import get_session
from garage_ebay.models import Base, Item
from garage_ebay.schemas import ItemRead
from garage_ebay.services.items import get_preferences
from garage_ebay.services.photos import MAX_UPLOAD_BYTES, label_paths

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
    read.label_count = len(label_paths(item.id))
    return read


def read_upload(file: UploadFile) -> bytes:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Photos can be up to 20 MB.")
    return data
