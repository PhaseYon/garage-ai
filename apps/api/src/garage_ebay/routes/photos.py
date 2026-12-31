import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse

from garage_ebay.models import Photo
from garage_ebay.routes.deps import ItemDep, SessionDep, find, read_item, read_upload
from garage_ebay.schemas import ItemRead
from garage_ebay.services import photos as photo_service

router = APIRouter(tags=["photos"])


def jpeg_file(path: Path) -> FileResponse:
    if not path.is_file():
        raise HTTPException(404, "Photo not found")
    return FileResponse(path, media_type="image/jpeg")


@router.post("/items/{item_id}/photos", status_code=201)
def upload(item: ItemDep, file: UploadFile, session: SessionDep) -> ItemRead:
    photo_service.add_photo(session, item, read_upload(file))
    return read_item(session, item)


@router.get("/photos/{photo_id}")
def show(photo_id: uuid.UUID) -> FileResponse:
    return jpeg_file(photo_service.photo_path(photo_id))


@router.get("/items/{item_id}/labels/{number}")
def show_label(item: ItemDep, number: int) -> FileResponse:
    return jpeg_file(photo_service.label_path(item.id, number))


@router.delete("/photos/{photo_id}")
def delete(photo_id: uuid.UUID, session: SessionDep) -> ItemRead:
    photo = find(session, Photo, photo_id)
    return read_item(session, photo_service.delete_photo(session, photo))
