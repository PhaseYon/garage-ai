import uuid

from fastapi import APIRouter, HTTPException

from garage_ebay.models import Item, Photo
from garage_ebay.routes.access import GarageDep
from garage_ebay.routes.deps import SessionDep
from garage_ebay.routes.find import ItemDep, read_item
from garage_ebay.schemas import ItemRead, NewPhoto
from garage_ebay.services.photos import add_photo, delete_photo

router = APIRouter(tags=["photos"])


@router.post("/items/{item_id}/photos", status_code=201)
def add(item: ItemDep, body: NewPhoto, session: SessionDep) -> ItemRead:
    add_photo(session, item, body.upload_id)
    return read_item(item)


@router.delete("/photos/{photo_id}")
def delete(photo_id: uuid.UUID, garage: GarageDep, session: SessionDep) -> ItemRead:
    photo = session.get(Photo, photo_id)
    if photo is None or session.get_one(Item, photo.item_id).garage_id != garage.id:
        raise HTTPException(404, "Photo not found")
    return read_item(delete_photo(session, photo))
