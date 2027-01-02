import io
import uuid
from collections.abc import Sequence

from PIL import Image, ImageOps
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from garage_ebay.models import Garage, Item, Photo, PriceRun
from garage_ebay.services.garages import next_number
from garage_ebay.services.items import lock_editable, save_edit
from garage_ebay.services.queue import enqueue
from garage_ebay.services.storage import PUBLIC_FOLDER, storage

MAX_SIDE = 1600
MAX_LABEL_SIDE = 2576
MAX_LABELS = 5


class InvalidImageError(Exception):
    pass


def upload_key(upload_id: uuid.UUID) -> str:
    return f"uploads/{upload_id}"


def label_keys(item: Item) -> list[str]:
    return [
        f"labels/{item.retry_of_id or item.id}-{number}.jpg" for number in range(item.label_count)
    ]


def photo_key(photo_id: uuid.UUID) -> str:
    return f"{PUBLIC_FOLDER}{photo_id}.jpg"


def photo_link(photo_id: uuid.UUID) -> str:
    return storage().link(photo_key(photo_id))


def label_links(item: Item) -> list[str]:
    return [storage().link(key) for key in label_keys(item)]


def read_labels(item: Item) -> list[bytes]:
    return [storage().read(key) for key in label_keys(item)]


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


def take_upload(upload_id: uuid.UUID, max_side: int = MAX_SIDE) -> bytes:
    key = upload_key(upload_id)
    jpeg = clean_jpeg(storage().read(key), max_side)
    storage().delete(key)
    return jpeg


def save_labels(item: Item, jpegs: Sequence[bytes]) -> None:
    old = label_keys(item)
    item.label_count = len(jpegs)
    new = label_keys(item)
    for key, jpeg in zip(new, jpegs, strict=True):
        storage().write(key, jpeg)
    if extra := old[len(new) :]:
        storage().delete(*extra)


def add_box(
    session: Session,
    garage: Garage,
    labels: list[uuid.UUID],
    box_id: uuid.UUID | None = None,
    **fields: str | None,
) -> Item:
    jpegs = [take_upload(label, MAX_LABEL_SIDE) for label in labels]
    item = Item(
        id=box_id or uuid.uuid7(),
        garage=garage,
        number=next_number(session, garage),
        **fields,
    )
    session.add(item)
    session.flush()
    save_labels(item, jpegs)
    enqueue(session, item)
    return item


def add_photo(session: Session, item: Item, upload_id: uuid.UUID) -> None:
    if any(photo.id == upload_id for photo in item.photos):
        return
    jpeg = take_upload(upload_id)
    lock_editable(session, item)
    photo = Photo(id=upload_id)
    item.photos.append(photo)
    session.flush()
    storage().write(photo_key(photo.id), jpeg)
    save_edit(session, item)


def delete_photo(session: Session, photo: Photo) -> Item:
    item = session.get_one(Item, photo.item_id)
    key = photo_key(photo.id)
    lock_editable(session, item)
    item.photos.remove(photo)
    session.delete(photo)
    save_edit(session, item)
    storage().delete(key)
    return item


def delete_rows(session: Session, ids: Sequence[uuid.UUID]) -> None:
    session.execute(delete(Photo).where(Photo.item_id.in_(ids)))
    session.execute(delete(PriceRun).where(PriceRun.item_id.in_(ids)))
    session.execute(delete(Item).where(Item.id.in_(ids)))


def delete_items(session: Session, items: Sequence[Item]) -> None:
    keys = [
        key
        for item in items
        for key in (*label_keys(item), *(photo_key(photo.id) for photo in item.photos))
    ]
    ids = [item.id for item in items]
    retries = session.scalars(select(Item.id).where(Item.retry_of_id.in_(ids))).all()
    delete_rows(session, [*retries, *ids])
    session.commit()
    storage().delete(*keys)
