import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Item, ItemStatus, Photo
from tests.conftest import jpeg, upload


def scan(client: TestClient) -> dict[str, object]:
    response = client.post("/items/scan", json={"labels": [upload(client, jpeg())]})
    assert response.status_code == 201, response.text
    body: dict[str, object] = response.json()
    return body


def test_scan_saves_every_label_apart_from_the_photos(client: TestClient) -> None:
    labels = [upload(client, jpeg(3000, 1000)), upload(client, jpeg())]
    item = client.post("/items/scan", json={"labels": labels}).json()

    assert (item["status"], item["research_state"], item["condition"]) == (
        "scanned",
        "waiting",
        "new",
    )
    assert (len(item["labels"]), item["photos"]) == (2, [])
    label = Image.open(io.BytesIO(client.get(item["labels"][0].removeprefix("/api")).content))
    assert label.size == (2576, 859)
    assert client.get(f"/items/{item['id']}").json() == item


def test_a_box_takes_up_to_five_labels(client: TestClient) -> None:
    labels = [upload(client, jpeg()) for _ in range(6)]

    assert client.post("/items/scan", json={"labels": labels}).status_code == 422
    assert client.post("/items/scan", json={"labels": labels[:5]}).status_code == 201


@pytest.mark.parametrize("fields", [{}, {"product_name": "  "}, {"product_name": "x" * 201}])
def test_a_box_needs_a_label_or_a_name(client: TestClient, fields: dict[str, str]) -> None:
    assert client.post("/items/scan", json=fields).status_code == 422
    assert client.get("/items").json() == []


def test_an_unreadable_label_saves_nothing(client: TestClient, session: Session) -> None:
    labels = [upload(client, jpeg()), upload(client, b"not an image")]

    assert client.post("/items/scan", json={"labels": labels}).status_code == 422
    assert session.scalar(select(func.count()).select_from(Item)) == 0
    assert not (get_settings().photo_dir / "labels").exists()


def test_get_unknown_item_is_404(client: TestClient) -> None:
    assert client.get(f"/items/{uuid.uuid4()}").status_code == 404


def test_list_items_newest_first(client: TestClient) -> None:
    first = scan(client)
    second = scan(client)

    assert [i["id"] for i in client.get("/items").json()] == [second["id"], first["id"]]


def ready_item(session: Session, **fields: object) -> Item:
    values = {
        "title": "Sony headphones",
        "category_id": "112529",
        "brand": "Sony",
        "item_type": "Headphones",
        "market_price": 62,
        **fields,
    }
    item = Item(status=ItemStatus.READY, photos=[Photo()], **values)
    session.add(item)
    session.commit()
    return item


def test_price_follows_default_then_item_discount(client: TestClient, session: Session) -> None:
    url = f"/items/{ready_item(session).id}"

    assert client.get(url).json()["price"] == "49.60"
    assert client.get(url).json()["payout"] == "42.05"

    client.put("/preferences", json={"discount_percent": 30})
    assert client.get(url).json()["price"] == "43.40"

    assert client.patch(url, json={"discount_percent": 50}).json()["price"] == "31.00"
    assert client.patch(url, json={"final_price": "20.00"}).json()["price"] == "20.00"
    assert client.patch(url, json={"discount_percent": None}).json()["price"] == "43.40"


def test_a_box_is_ready_once_it_has_everything(client: TestClient, session: Session) -> None:
    url = f"/items/{ready_item(session).id}"

    for detail in ("title", "category_id", "brand", "item_type"):
        kept = client.get(url).json()[detail]
        assert client.patch(url, json={detail: None}).json()["status"] == "scanned"
        assert client.patch(url, json={detail: kept}).json()["status"] == "ready"
    photo = client.get(url).json()["photos"][0]["id"]
    assert client.delete(f"/photos/{photo}").json()["status"] == "scanned"
    added = client.post(f"{url}/photos", json={"upload_id": upload(client, jpeg())}).json()
    assert added["status"] == "ready"
    assert client.patch(url, json={"category_id": None}).json()["status"] == "scanned"
    ready = client.patch(url, json={"category_id": "112529"}).json()

    assert ready["status"] == "ready"
    assert ready["category"].endswith("> Headphones")


def test_a_rejected_box_needs_everything_to_go_again(client: TestClient, session: Session) -> None:
    item = ready_item(session, category_id=None)
    item.status = ItemStatus.FAILED
    session.commit()
    url = f"/items/{item.id}"

    assert client.post(f"{url}/status", json={"status": "ready"}).status_code == 409
    client.patch(url, json={"category_id": "112529"})
    assert client.post(f"{url}/status", json={"status": "ready"}).json()["status"] == "ready"


@pytest.mark.parametrize(
    ("start", "target", "code"),
    [
        ("exported", "listed", 200),
        ("listed", "sold", 200),
        ("sold", "shipped", 200),
        ("scanned", "archived", 200),
        ("scanned", "sold", 409),
        ("listed", "archived", 409),
        ("archived", "sold", 409),
        ("ended", "ready", 200),
        ("scanned", "ready", 409),
    ],
)
def test_status_moves(
    client: TestClient, session: Session, start: str, target: str, code: int
) -> None:
    item = ready_item(session)
    item.status = ItemStatus(start)
    session.commit()

    response = client.post(f"/items/{item.id}/status", json={"status": target})

    assert response.status_code == code


@pytest.mark.parametrize(("category_id", "status"), [("112529", "ready"), (None, "scanned")])
def test_an_archived_box_comes_back(
    client: TestClient, session: Session, category_id: str | None, status: str
) -> None:
    item = ready_item(session, category_id=category_id)
    item.status = ItemStatus.ARCHIVED
    session.commit()

    moved = client.post(f"/items/{item.id}/status", json={"status": "scanned"}).json()

    assert moved["status"] == status


def test_exported_item_cannot_be_edited(client: TestClient, session: Session) -> None:
    item = ready_item(session)
    item.status = ItemStatus.EXPORTED
    session.commit()

    assert client.patch(f"/items/{item.id}", json={"title": "x"}).status_code == 409


def test_a_box_needs_the_fields_ebay_requires(client: TestClient, session: Session) -> None:
    url = f"/items/{ready_item(session).id}"

    moved = client.patch(url, json={"category_id": "11197"}).json()
    assert (moved["status"], moved["specifics"]) == ("scanned", {"Compatible Brand": None})

    typed = {"Compatible Brand": "for hp", "Not a field": "x"}
    filled = client.patch(url, json={"specifics": typed}).json()
    assert (filled["status"], filled["specifics"]) == ("ready", {"Compatible Brand": "For HP"})

    assert client.patch(url, json={"category_id": "112529"}).json()["specifics"] == {}


def test_ebay_fields_are_looked_up_by_category(client: TestClient) -> None:
    rules = client.get("/categories/11197/fields").json()

    assert rules["required"] == ["Compatible Brand"]
    assert "For HP" in rules["suggestions"]["Compatible Brand"]
    assert client.get("/categories/112529/fields").json() == {"required": [], "suggestions": {}}
