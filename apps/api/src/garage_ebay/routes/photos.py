import uuid

from fastapi import APIRouter

from garage_ebay.models import Photo
from garage_ebay.routes.deps import ItemDep, SessionDep, find, read_item
from garage_ebay.schemas import ItemRead, NewPhoto
from garage_ebay.services.photos import add_photo, delete_photo

router = APIRouter(tags=["photos"])


@router.post("/items/{item_id}/photos", status_code=201)
def add(item: ItemDep, body: NewPhoto, session: SessionDep) -> ItemRead:
    add_photo(session, item, body.upload_id)
    return read_item(session, item)


@router.delete("/photos/{photo_id}")
def delete(photo_id: uuid.UUID, session: SessionDep) -> ItemRead:
    return read_item(session, delete_photo(session, find(session, Photo, photo_id)))
