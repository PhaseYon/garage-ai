import uuid
from contextlib import suppress

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from garage_ebay.models import Photo, ResearchState
from garage_ebay.routes.deps import ItemDep, SessionDep, read_item
from garage_ebay.schemas import ItemRead
from garage_ebay.services import photos as photo_service
from garage_ebay.services.items import ItemRuleError
from garage_ebay.services.research import begin_research, run_research

router = APIRouter(tags=["photos"])


@router.post(
    "/items/{item_id}/photos", status_code=status.HTTP_201_CREATED, response_model=ItemRead
)
def upload(
    item: ItemDep, file: UploadFile, session: SessionDep, background: BackgroundTasks
) -> ItemRead:
    data = file.file.read(photo_service.MAX_UPLOAD_BYTES + 1)
    if len(data) > photo_service.MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Photos can be up to 20 MB.")
    try:
        photo_service.add_photo(session, item, data)
    except photo_service.InvalidImageError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "This file isn't a photo we can read. Use a JPEG, PNG or WebP.",
        ) from error
    if item.research_state is ResearchState.PENDING:
        with suppress(ItemRuleError):
            begin_research(session, item)
            background.add_task(run_research, item.id)
    return read_item(session, item)


@router.get("/photos/{photo_id}", response_class=FileResponse)
def show(photo_id: uuid.UUID) -> FileResponse:
    path = photo_service.photo_path(photo_id)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Photo not found")
    return FileResponse(path, media_type="image/jpeg")


@router.delete("/photos/{photo_id}", response_model=ItemRead)
def delete(photo_id: uuid.UUID, session: SessionDep) -> ItemRead:
    photo = session.get(Photo, photo_id)
    if photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Photo not found")
    return read_item(session, photo_service.delete_photo(session, photo))
