import io
import logging
import uuid
from collections.abc import Sequence
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image, ImageOps
from sqlalchemy import func
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Item, Photo, ResearchState
from garage_ebay.services.items import ItemRuleError, lock_editable, save_edit

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_SIDE = 1600
MAX_LABEL_SIDE = 2576
MAX_LABELS = 5
PUBLIC_FOLDER = "photos"

logger = logging.getLogger(__name__)


class InvalidImageError(Exception):
    pass


def photo_path(photo_id: uuid.UUID) -> Path:
    return get_settings().photo_dir / f"{photo_id}.jpg"


def label_path(item_id: uuid.UUID, number: int) -> Path:
    return get_settings().photo_dir / f"labels/{item_id}-{number}.jpg"


def label_paths(item_id: uuid.UUID) -> list[Path]:
    paths = (label_path(item_id, number) for number in range(MAX_LABELS))
    return [path for path in paths if path.is_file()]


def photo_url(photo: Photo) -> str:
    settings = get_settings()
    host = f"{settings.s3_bucket}.s3.{settings.aws_region}.amazonaws.com"
    return f"https://{host}/{PUBLIC_FOLDER}/{photo.id}.jpg"


def publish_photos(photos: Sequence[Photo]) -> None:
    settings = get_settings()
    try:
        s3 = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
        for photo in photos:
            s3.put_object(
                Bucket=settings.s3_bucket,
                Key=f"{PUBLIC_FOLDER}/{photo.id}.jpg",
                Body=photo_path(photo.id).read_bytes(),
                ContentType="image/jpeg",
            )
    except (BotoCoreError, ClientError) as error:
        logger.warning("Photos can't be uploaded: %s", error)
        raise ItemRuleError(
            "Couldn't upload the photos to S3, so nothing was exported. "
            "Check the S3 settings in apps/api/.env."
        ) from error


def clean_jpeg(data: bytes, max_side: int = MAX_SIDE) -> bytes:
    try:
        with Image.open(io.BytesIO(data)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise InvalidImageError from error
    image.thumbnail((max_side, max_side))
    image.info.clear()
    output = io.BytesIO()
    image.save(output, "JPEG", quality=88)
    return output.getvalue()


def add_box(session: Session, labels: list[bytes], product_name: str | None) -> Item:
    jpegs = [clean_jpeg(label, MAX_LABEL_SIDE) for label in labels]
    item = Item(
        product_name=product_name, research_state=ResearchState.WAITING, research_at=func.now()
    )
    session.add(item)
    session.flush()
    for number, jpeg in enumerate(jpegs):
        save_file(label_path(item.id, number), jpeg)
    session.commit()
    return item


def add_photo(session: Session, item: Item, data: bytes) -> None:
    jpeg = clean_jpeg(data)
    lock_editable(session, item)
    photo = Photo()
    item.photos.append(photo)
    session.flush()
    save_file(photo_path(photo.id), jpeg)
    save_edit(session, item)


def save_file(path: Path, jpeg: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(jpeg)


def delete_photo(session: Session, photo: Photo) -> Item:
    item = session.get_one(Item, photo.item_id)
    path = photo_path(photo.id)
    lock_editable(session, item)
    item.photos.remove(photo)
    session.delete(photo)
    save_edit(session, item)
    path.unlink(missing_ok=True)
    return item
