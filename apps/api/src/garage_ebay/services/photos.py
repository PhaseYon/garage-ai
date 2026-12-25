import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Item, Photo
from garage_ebay.services.items import lock_editable, save_edit

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_SIDE = 1600


class InvalidImageError(Exception):
    pass


def photo_path(photo_id: uuid.UUID) -> Path:
    return get_settings().photo_dir / f"{photo_id}.jpg"


def clean_jpeg(data: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(data)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise InvalidImageError from error
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    image.info.clear()
    output = io.BytesIO()
    image.save(output, "JPEG", quality=88)
    return output.getvalue()


def add_photo(session: Session, item: Item, data: bytes) -> None:
    jpeg = clean_jpeg(data)
    lock_editable(session, item)
    photo = Photo()
    item.photos.append(photo)
    session.flush()
    path = photo_path(photo.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(jpeg)
    save_edit(session, item)


def delete_photo(session: Session, photo: Photo) -> Item:
    item = session.get_one(Item, photo.item_id)
    path = photo_path(photo.id)
    lock_editable(session, item)
    session.delete(photo)
    session.flush()
    session.expire(item, ["photos"])
    save_edit(session, item)
    path.unlink(missing_ok=True)
    return item
