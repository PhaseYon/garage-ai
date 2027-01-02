import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, UploadFile
from fastapi.responses import FileResponse

from garage_ebay.schemas import UploadLink
from garage_ebay.services.photos import upload_key
from garage_ebay.services.storage import MAX_UPLOAD_BYTES, Bucket, Folder, storage

router = APIRouter(tags=["uploads"])


def local_folder() -> Folder:
    store = storage()
    if isinstance(store, Bucket):
        raise HTTPException(404, "Photos are in S3.")
    return store


FolderDep = Annotated[Folder, Depends(local_folder)]


@router.post("/uploads", status_code=201)
def create_link() -> UploadLink:
    upload_id = uuid.uuid7()
    url, fields = storage().upload_link(upload_key(upload_id))
    return UploadLink(id=upload_id, url=url, fields=fields)


@router.post("/files/uploads/{upload_id}", status_code=204)
def save_file(upload_id: uuid.UUID, file: UploadFile, folder: FolderDep) -> None:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Photos can be up to 20 MB.")
    folder.write(upload_key(upload_id), data)


@router.get("/files/{kind}/{name}")
def show_file(
    kind: Literal["labels", "photos"],
    name: Annotated[str, Path(pattern=r"^[0-9a-f-]+\.jpg$")],
    folder: FolderDep,
) -> FileResponse:
    path = folder.path(f"{kind}/{name}")
    if not path.is_file():
        raise HTTPException(404, "Photo not found")
    return FileResponse(path, media_type="image/jpeg")
