import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Item, ItemStatus
from garage_ebay.services import photos

ORIENTATION, MAKE, GPS = 0x0112, 0x010F, 0x8825


def jpeg_with_metadata() -> bytes:
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    exif[MAKE] = "SecretPhone"
    exif.get_ifd(GPS)[1] = "N"
    output = io.BytesIO()
    Image.new("RGB", (2000, 1000), "red").save(
        output, "JPEG", exif=exif, comment=b"SecretComment", xmp=b"SecretXmp", icc_profile=b"Secret"
    )
    return output.getvalue()


def test_photo_is_turned_shrunk_and_stripped(client: TestClient, item: Item) -> None:
    source = jpeg_with_metadata()
    assert source.count(b"Secret") == 4

    response = client.post(f"/items/{item.id}/photos", files={"file": source})
    assert response.status_code == 201
    assert response.json()["status"] == "photographed"
    url = f"/photos/{response.json()['photos'][0]['id']}"
    saved = client.get(url)

    assert saved.headers["content-type"] == "image/jpeg"
    assert b"Secret" not in saved.content
    with Image.open(io.BytesIO(saved.content)) as image:
        assert image.size == (800, 1600)
        assert not image.getexif()

    deleted = client.delete(url).json()
    assert (deleted["photos"], deleted["status"]) == ([], "scanned")
    assert client.get(url).status_code == 404
    assert not list(get_settings().photo_dir.iterdir())


def test_bad_uploads_are_rejected(
    client: TestClient, session: Session, item: Item, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = f"/items/{item.id}/photos"
    photo = jpeg_with_metadata()

    assert client.post(url, files={"file": b"not an image"}).status_code == 422
    assert client.post(url, files={"file": photo[: len(photo) // 2]}).status_code == 422
    with monkeypatch.context() as patch:
        patch.setattr(photos, "MAX_UPLOAD_BYTES", 100)
        assert client.post(url, files={"file": photo}).status_code == 413
    item.status = ItemStatus.EXPORTED
    session.commit()
    assert client.post(url, files={"file": photo}).status_code == 409


def test_unknown_photo_is_404(client: TestClient) -> None:
    assert client.get(f"/photos/{uuid.uuid4()}").status_code == 404
    assert client.delete(f"/photos/{uuid.uuid4()}").status_code == 404
