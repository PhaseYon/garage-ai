import base64
import io
import json
import uuid

import pytest
import requests
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Item, ItemStatus
from garage_ebay.routes import uploads
from garage_ebay.services.storage import MAX_UPLOAD_BYTES, s3_client
from tests.conftest import BUCKET, jpeg, upload

ORIENTATION, MAKE, GPS = 0x0112, 0x010F, 0x8825


def jpeg_with_metadata() -> bytes:
    exif = Image.Exif()
    exif[ORIENTATION] = 6
    exif[MAKE] = "SecretPhone"
    exif.get_ifd(GPS)[1] = "N"
    return jpeg(
        2000, 1000, exif=exif, comment=b"SecretComment", xmp=b"SecretXmp", icc_profile=b"Secret"
    )


def assert_clean(photo: bytes) -> None:
    assert b"Secret" not in photo
    with Image.open(io.BytesIO(photo)) as image:
        assert image.size == (800, 1600)
        assert not image.getexif()


def test_photo_is_turned_shrunk_and_stripped(client: TestClient, item: Item) -> None:
    source = jpeg_with_metadata()
    assert source.count(b"Secret") == 4

    response = client.post(f"/items/{item.id}/photos", json={"upload_id": upload(client, source)})
    assert response.status_code == 201
    photo = response.json()["photos"][0]
    saved = client.get(photo["url"].removeprefix("/api"))

    assert saved.headers["content-type"] == "image/jpeg"
    assert_clean(saved.content)

    assert client.delete(f"/photos/{photo['id']}").json()["photos"] == []
    assert client.get(photo["url"].removeprefix("/api")).status_code == 404
    assert [path for path in get_settings().photo_dir.rglob("*") if path.is_file()] == []


@pytest.mark.usefixtures("aws")
def test_only_clean_photos_are_public_in_s3(client: TestClient, item: Item) -> None:
    def files() -> list[str]:
        found = s3_client().list_objects_v2(Bucket=BUCKET).get("Contents", [])
        return [file["Key"] for file in found]

    sent = upload(client, jpeg_with_metadata())
    assert files() == [f"uploads/{sent}"]

    body = client.post(f"/items/{item.id}/photos", json={"upload_id": sent}).json()
    photo = body["photos"][0]
    key = f"photos/{photo['id']}.jpg"
    assert photo["url"] == f"https://{BUCKET}.s3.us-east-2.amazonaws.com/{key}"
    assert files() == [key]

    repeated = client.post(f"/items/{item.id}/photos", json={"upload_id": sent})
    assert (repeated.status_code, len(repeated.json()["photos"])) == (201, 1)
    assert_clean(s3_client().get_object(Bucket=BUCKET, Key=key)["Body"].read())

    scanned = client.post("/items/scan", json={"labels": [upload(client, jpeg())]}).json()
    label = scanned["labels"][0]
    assert f"labels/{scanned['id']}-0.jpg?" in label
    assert "X-Amz-Signature=" in label
    assert requests.get(label).status_code == 200

    client.delete(f"/photos/{photo['id']}")
    with pytest.raises(ClientError):
        s3_client().head_object(Bucket=BUCKET, Key=key)


@pytest.mark.usefixtures("aws")
def test_an_s3_link_takes_one_photo_of_a_limited_size(client: TestClient) -> None:
    link = client.post("/uploads").json()

    assert link["url"] == f"https://{BUCKET}.s3.us-east-2.amazonaws.com/"
    assert link["fields"]["key"] == f"uploads/{link['id']}"
    policy = base64.b64decode(link["fields"]["policy"]).decode()
    assert json.loads(policy)["conditions"][0] == ["content-length-range", 1, MAX_UPLOAD_BYTES]
    assert client.get(f"/files/photos/{link['id']}.jpg").status_code == 404
    files = {"file": jpeg()}
    assert client.post(f"/files/uploads/{link['id']}", files=files).status_code == 404


def test_bad_uploads_are_rejected(
    client: TestClient, session: Session, item: Item, monkeypatch: pytest.MonkeyPatch
) -> None:
    photo = jpeg_with_metadata()

    def add(data: bytes) -> int:
        body = {"upload_id": upload(client, data)}
        return client.post(f"/items/{item.id}/photos", json=body).status_code

    assert add(b"not an image") == 422
    assert add(photo[: len(photo) // 2]) == 422
    with monkeypatch.context() as patch:
        patch.setattr(uploads, "MAX_UPLOAD_BYTES", 100)
        url = f"/files/uploads/{uuid.uuid4()}"
        assert client.post(url, files={"file": photo}).status_code == 413
    item.status = ItemStatus.EXPORTED
    session.commit()
    assert add(photo) == 409


@pytest.mark.parametrize(
    "path", ["/files/photos/..%2F..%2Fsecret.jpg", "/files/uploads/x.jpg", "/files/photos/.env"]
)
def test_other_files_cannot_be_read(client: TestClient, path: str) -> None:
    assert client.get(path).status_code in (404, 405, 422)


def test_unknown_photo_is_404(client: TestClient) -> None:
    assert client.get(f"/files/photos/{uuid.uuid4()}.jpg").status_code == 404
    assert client.delete(f"/photos/{uuid.uuid4()}").status_code == 404
