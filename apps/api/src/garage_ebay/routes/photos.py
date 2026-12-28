import uuid
from contextlib import suppress

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse

from garage_ebay.models import Photo, ResearchState
from garage_ebay.routes.deps import ItemDep, SessionDep, find, read_item
from garage_ebay.schemas import ItemRead
from garage_ebay.services import photos as photo_service
from garage_ebay.services.items import ItemRuleError
from garage_ebay.services.research import begin_research

router = APIRouter(tags=["photos"])


@router.post("/items/{item_id}/photos", status_code=201)
def upload(item: ItemDep, file: UploadFile, session: SessionDep) -> ItemRead:
    data = file.file.read(photo_service.MAX_UPLOAD_BYTES + 1)
    if len(data) > photo_service.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Photos can be up to 20 MB.")
    try:
        photo_service.add_photo(session, item, data)
    except photo_service.InvalidImageError as error:
        message = "This file isn't a photo we can read. Use a JPEG, PNG or WebP."
        raise HTTPException(422, message) from error
    if item.research_state in (ResearchState.PENDING, ResearchState.NEEDS_NAME):
        with suppress(ItemRuleError):
            begin_research(session, item)
    return read_item(session, item)


@router.get("/photos/{photo_id}")
def show(photo_id: uuid.UUID) -> FileResponse:
    path = photo_service.photo_path(photo_id)
    if not path.is_file():
        raise HTTPException(404, "Photo not found")
    return FileResponse(path, media_type="image/jpeg")


@router.delete("/photos/{photo_id}")
def delete(photo_id: uuid.UUID, session: SessionDep) -> ItemRead:
    photo = find(session, Photo, photo_id)
    return read_item(session, photo_service.delete_photo(session, photo))
