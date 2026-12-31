import csv
import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.exceptions import NoCredentialsError
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Condition, Export, Item, ItemStatus, Photo
from garage_ebay.services import photos
from garage_ebay.services.exports import (
    DRAFT_HEADER,
    LIVE_HEADER,
    as_html,
    build_drafts,
    build_listings,
    one_line,
)
from tests.conftest import jpeg

DRAFT_SHA256 = "90a49da84a18c417ae4611430090267de890c566648fe9cfd3030fa255dec4b1"
LIVE_SHA256 = "7bf2f22ce2f58f3ce30180cd553326c2387f7a75ac95d62a886bf1522078aeec"
START = datetime(2027, 1, 13, 18, tzinfo=UTC)


def add_item(session: Session, status: ItemStatus = ItemStatus.READY, **fields: object) -> Item:
    values = {"title": "Lamp", "category_id": "112529", "final_price": Decimal("49.60"), **fields}
    item = Item(status=status, **values)
    session.add(item)
    session.commit()
    return item


def test_row_survives_tricky_text(session: Session) -> None:
    item = add_item(
        session,
        title='=Lamp, 12" "retro"\n🎧',
        description='Big,\r\n"bright" & new\r\n\r\n<script>alert(1)</script>',
    )

    content = build_drafts([item])
    columns, row = list(csv.reader(content.splitlines()))[-2:]

    assert hashlib.sha256(DRAFT_HEADER.encode()).hexdigest() == DRAFT_SHA256
    assert content.startswith(DRAFT_HEADER)
    assert content.count("\n") == content.count("\r\n") == 6
    assert dict(zip(columns[1:], row[1:], strict=True)) == {
        "Custom label (SKU)": item.sku,
        "Category ID": "112529",
        "Title": 'Lamp, 12" "retro" 🎧',
        "UPC": "",
        "Price": "49.60",
        "Quantity": "1",
        "Item photo URL": "",
        "Condition ID": "NEW",
        "Description": '<p>Big, "bright" &amp; new</p><p>&lt;script&gt;alert(1)&lt;/script&gt;</p>',
        "Format": "FixedPrice",
    }
    assert row[0] == "Draft"


def test_description_becomes_escaped_paragraphs() -> None:
    assert (
        as_html("One\nline\n\n\n<b>2 & 3</b>\n")
        == "<p>One line</p><p>&lt;b&gt;2 &amp; 3&lt;/b&gt;</p>"
    )
    assert as_html("") == ""


def test_titles_with_a_leading_sign_are_kept() -> None:
    assert one_line("-20 Degree Sleeping Bag") == "-20 Degree Sleeping Bag"


@pytest.mark.parametrize(
    ("condition", "expected"),
    [("new", "NEW"), ("used", "USED"), ("open_box", ""), ("for_parts", "")],
)
def test_condition_column(session: Session, condition: str, expected: str) -> None:
    content = build_drafts([add_item(session, condition=Condition(condition))])

    assert list(csv.reader(content.splitlines()))[-1][8] == expected


def test_export_takes_only_ready_items_once(client: TestClient, session: Session) -> None:
    ready = add_item(session)
    waiting = add_item(session, ItemStatus.SCANNED)

    response = client.post("/exports")

    assert response.status_code == 201
    export = response.json()
    assert export["item_count"] == 1
    assert ready.status == ItemStatus.EXPORTED
    assert str(ready.export_id) == export["id"]
    assert waiting.status == ItemStatus.SCANNED
    assert client.post("/exports").status_code == 409
    assert client.get("/exports").json() == [export]


def test_exporting_locks_the_price(client: TestClient, session: Session) -> None:
    item = add_item(session, final_price=None, market_price=Decimal(62))

    client.post("/exports")
    client.put("/preferences", json={"discount_percent": 90})

    assert client.get(f"/items/{item.id}").json()["price"] == "49.60"
    assert ",49.60," in session.scalars(select(Export.content)).one()


def test_download_returns_the_stored_file(client: TestClient, session: Session) -> None:
    add_item(session, title="Lámpara 🎧")
    export_id = client.post("/exports").json()["id"]
    export = session.get_one(Export, export_id)

    response = client.get(f"/exports/{export_id}/file")

    assert response.content == export.content.encode()
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    day = export.created_at.astimezone().date()
    assert response.headers["content-disposition"] == (
        f'attachment; filename="ebay-drafts-{day}-1-items.csv"'
    )


def test_download_of_unknown_export_is_404(client: TestClient) -> None:
    assert client.get("/exports/00000000-0000-0000-0000-000000000000/file").status_code == 404


class FakeS3:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.uploads: list[dict[str, Any]] = []

    def put_object(self, **upload: Any) -> None:
        if self.error:
            raise self.error
        self.uploads.append(upload)


def use_s3(monkeypatch: pytest.MonkeyPatch, error: Exception | None = None) -> FakeS3:
    fake = FakeS3(error)
    monkeypatch.setattr(get_settings(), "s3_bucket", "boxes")
    monkeypatch.setattr(boto3, "client", lambda *_, **__: fake)
    return fake


def photo_item(client: TestClient, session: Session) -> Item:
    item = add_item(session, brand="HP", item_type="DDR4 SDRAM", description="16GB.")
    for _ in range(2):
        client.post(f"/items/{item.id}/photos", files={"file": jpeg()})
    return item


def last_row(content: str) -> dict[str, str]:
    columns, row = list(csv.reader(content.splitlines()))[-2:]
    return {name: value for name, value in zip(columns, row, strict=True) if value}


def test_a_bucket_makes_scheduled_listings_with_photo_links(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    s3 = use_s3(monkeypatch)
    item = photo_item(client, session)

    created = client.post("/exports").json()
    export = session.get_one(Export, created["id"])
    row = last_row(export.content)

    keys = [f"photos/{photo.id}.jpg" for photo in item.photos]
    assert [(upload["Bucket"], upload["Key"]) for upload in s3.uploads] == [
        ("boxes", key) for key in keys
    ]
    assert row["PicURL"].split("|") == [
        f"https://boxes.s3.us-east-1.amazonaws.com/{key}" for key in keys
    ]
    assert export.starts_at
    assert timedelta(hours=23) < export.starts_at - datetime.now(UTC) <= timedelta(hours=24)
    assert row["ScheduleTime"] == f"{export.starts_at.astimezone(UTC):%Y-%m-%d %H:%M:%S}"
    download = client.get(f"/exports/{export.id}/file")
    assert download.content.startswith(b"\xef\xbb\xbfInfo,Version=1.0.0")
    assert "ebay-listings-" in download.headers["content-disposition"]


def test_a_live_row_has_everything_ebay_requires(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_s3(monkeypatch)
    monkeypatch.setattr(photos, "photo_path", lambda _: Path(__file__))
    item = add_item(session, brand="HP", item_type="DDR4 SDRAM", photos=[Photo()])

    content = build_listings([item], START)
    row = last_row(content)

    assert hashlib.sha256(LIVE_HEADER.encode()).hexdigest() == LIVE_SHA256
    assert content.startswith(LIVE_HEADER)
    required = {name for name in next(csv.reader([LIVE_HEADER.splitlines()[-1]])) if name[0] == "*"}
    assert required <= row.keys()
    action, *_ = row
    assert row.pop(action) == "Add"
    assert row.pop("PicURL").endswith(".jpg")
    assert row == {
        "CustomLabel": item.sku,
        "*Category": "112529",
        "*Title": "Lamp",
        "ScheduleTime": "2027-01-13 18:00:00",
        "*ConditionID": "1000",
        "*C:Brand": "HP",
        "*C:Type": "DDR4 SDRAM",
        "*Description": "<p>Lamp</p>",
        "*Format": "FixedPrice",
        "*Duration": "GTC",
        "*StartPrice": "49.60",
        "*Quantity": "1",
        "*Location": "Queens Village, NY",
        "ShippingType": "Flat",
        "ShippingService-1:Option": "USPSPriority",
        "ShippingService-1:Cost": "0.00",
        "*DispatchTimeMax": "3",
        "*ReturnsAcceptedOption": "ReturnsAccepted",
        "ReturnsWithinOption": "Days_30",
        "RefundOption": "MoneyBack",
        "ShippingCostPaidByOption": "Buyer",
    }


def test_a_failed_photo_upload_exports_nothing(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_s3(monkeypatch, NoCredentialsError())
    item = photo_item(client, session)

    response = client.post("/exports")

    assert response.status_code == 409
    assert "S3" in response.json()["detail"]
    session.refresh(item)
    assert item.status == ItemStatus.READY
    assert client.get("/exports").json() == []
