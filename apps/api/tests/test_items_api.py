import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.models import Garage, Item, ItemStatus
from tests.conftest import add_item, export, jpeg, ready_item, upload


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


def test_a_repeated_scan_makes_one_box(client: TestClient) -> None:
    box = {"id": str(uuid.uuid4()), "product_name": "HP 653957-001", "shelf": " B2 "}

    first = client.post("/items/scan", json=box)
    second = client.post("/items/scan", json=box)

    assert (first.status_code, first.json()) == (201, second.json())
    assert (first.json()["id"], first.json()["shelf"]) == (box["id"], "B2")
    assert len(client.get("/items").json()) == 1


def test_boxes_are_numbered_and_a_number_is_never_reused(client: TestClient) -> None:
    first, second = scan(client), scan(client)
    client.post("/items/delete", json={"ids": [second["id"]]})

    assert [first["number"], first["sku"], scan(client)["number"]] == [1, "GE-1", 3]


def test_an_unchanged_list_is_not_sent_again(
    client: TestClient, session: Session, garage: Garage
) -> None:
    item = ready_item(session, garage)

    def refresh(version: str = "") -> tuple[int, str]:
        response = client.get("/items", headers={"If-None-Match": version})
        return response.status_code, response.headers["etag"]

    _, version = refresh()
    assert refresh(version) == (304, version)
    assert refresh(f"W/{version}") == (304, version)
    for change in ({"title": "Lamp"}, {"shelf": "B2"}):
        client.patch(f"/items/{item.id}", json=change)
        status, newer = refresh(version)
        assert (status, newer != version) == (200, True)
        version = newer
    client.patch("/garage", json={"discount_percent": 50})
    assert refresh(version)[0] == 200


def test_price_follows_the_garage_then_the_box(
    client: TestClient, session: Session, garage: Garage
) -> None:
    url = f"/items/{ready_item(session, garage).id}"

    assert client.get(url).json()["price"] == "49.60"
    assert client.get(url).json()["payout"] == "42.05"

    client.patch("/garage", json={"discount_percent": 30})
    assert client.get(url).json()["price"] == "43.40"

    assert client.patch(url, json={"discount_percent": 50}).json()["price"] == "31.00"
    assert client.patch(url, json={"final_price": "20.00"}).json()["price"] == "20.00"
    assert client.patch(url, json={"discount_percent": None}).json()["price"] == "43.40"


def test_a_box_is_ready_once_it_has_everything(
    client: TestClient, session: Session, garage: Garage
) -> None:
    url = f"/items/{ready_item(session, garage).id}"

    names = {"title": "title", "category_id": "category", "brand": "brand", "item_type": "type"}
    for detail, name in names.items():
        kept = client.get(url).json()[detail]
        cleared = client.patch(url, json={detail: None}).json()
        assert (cleared["status"], cleared["missing"]) == ("scanned", [name])
        assert client.patch(url, json={detail: kept}).json()["status"] == "ready"
    photo = client.get(url).json()["photos"][0]["id"]
    assert client.delete(f"/photos/{photo}").json()["missing"] == ["photo"]
    added = client.post(f"{url}/photos", json={"upload_id": upload(client, jpeg())}).json()
    assert (added["status"], added["missing"]) == ("ready", [])


def move(client: TestClient, status: str, *items: Item) -> int:
    body = {"ids": [str(item.id) for item in items], "status": status}
    return client.post("/items/status", json=body).status_code


def test_a_rejected_box_needs_everything_to_go_again(
    client: TestClient, session: Session, garage: Garage
) -> None:
    item = ready_item(session, garage, category_id=None)
    item.status = ItemStatus.FAILED
    session.commit()

    assert move(client, "ready", item) == 409
    client.patch(f"/items/{item.id}", json={"category_id": "112529"})
    assert move(client, "ready", item) == 200


def test_each_stage_saves_its_date_and_can_be_undone(
    client: TestClient, session: Session, garage: Garage
) -> None:
    item = ready_item(session, garage)
    export(client, item)
    dates = ("listed_at", "sold_at", "shipped_at")

    for reached, status in enumerate(("listed", "sold", "shipped"), 1):
        assert move(client, status, item) == 200
        assert [bool(getattr(item, name)) for name in dates] == [n < reached for n in range(3)]
    listed_at, sold_at = item.listed_at, item.sold_at

    move(client, "sold", item)
    assert (item.listed_at, item.sold_at, item.shipped_at) == (listed_at, sold_at, None)
    client.patch(f"/items/{item.id}", json={"sold_price": "40.00", "shipping_cost": "5.00"})
    move(client, "listed", item)
    assert (item.listed_at, item.sold_at) == (listed_at, None)
    assert (item.sold_price, item.shipping_cost) == (None, None)
    move(client, "exported", item)
    assert item.listed_at is None


def test_putting_a_box_back_can_be_undone(
    client: TestClient, session: Session, garage: Garage
) -> None:
    item = ready_item(session, garage)
    export(client, item)
    move(client, "listed", item)
    move(client, "ended", item)
    listed_at = item.listed_at

    assert move(client, "ready", item) == 200
    assert move(client, "ended", item) == 200
    assert (item.listed_at, str(item.exported_price)) == (listed_at, "49.60")


def test_a_box_listed_by_hand_keeps_its_price(
    client: TestClient, session: Session, garage: Garage
) -> None:
    item = ready_item(session, garage)

    assert move(client, "exported", item) == 409
    assert move(client, "listed", item) == 200
    client.patch("/garage", json={"discount_percent": 50})

    assert client.get(f"/items/{item.id}").json()["price"] == "49.60"


def test_moving_several_boxes_is_all_or_nothing(
    client: TestClient, session: Session, garage: Garage
) -> None:
    ready = ready_item(session, garage)
    unfinished = add_item(session, garage, title="Lamp")

    body = {"ids": [str(ready.id), str(unfinished.id)], "status": "listed"}
    refused = client.post("/items/status", json=body)

    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        f"Box {unfinished.number} still needs: price, category, brand, type, photo."
    )
    session.rollback()
    assert ready.status is ItemStatus.READY


def test_what_a_box_really_sold_for(client: TestClient, session: Session, garage: Garage) -> None:
    item = ready_item(session, garage)
    url = f"/items/{item.id}"
    sale = {"sold_price": "40.00", "shipping_cost": "8.25", "sold_at": "2026-12-20T17:00:00Z"}

    assert client.patch(url, json=sale).status_code == 409
    move(client, "sold", item)
    assert client.patch(url, json={"shipped_at": "2026-12-20T17:00:00Z"}).status_code == 409
    assert client.get(url).json()["payout"] == "42.05"
    sold = client.patch(url, json=sale).json()

    assert (sold["price"], sold["payout"], sold["sold_at"]) == (
        "49.60",
        "25.58",
        "2026-12-20T17:00:00Z",
    )
    for wrong in ("0020-12-20T17:00:00Z", "2062-12-20T17:00:00Z"):
        assert client.patch(url, json={"sold_at": wrong}).status_code == 422


def test_an_archived_box_comes_back_where_it_was(
    client: TestClient, session: Session, garage: Garage
) -> None:
    item = ready_item(session, garage)
    move(client, "sold", item)

    def archive(archived: bool) -> dict[str, object]:
        body = {"ids": [str(item.id)], "archived": archived}
        moved: list[dict[str, object]] = client.post("/items/archive", json=body).json()
        return moved[0]

    assert archive(True)["archived_at"]
    assert (archive(False)["archived_at"], item.status) == (None, ItemStatus.SOLD)


def test_deleting_a_box_removes_its_files(
    client: TestClient, session: Session, garage: Garage
) -> None:
    kept, gone = scan(client), scan(client)
    client.post(f"/items/{gone['id']}/photos", json={"upload_id": upload(client, jpeg())})

    assert client.post("/items/delete", json={"ids": [gone["id"]]}).status_code == 204

    assert client.get(f"/items/{gone['id']}").status_code == 404
    files = [path.name for path in get_settings().photo_dir.rglob("*") if path.is_file()]
    assert files == [f"{kept['id']}-0.jpg"]
    assert client.post("/items/delete", json={"ids": [gone["id"]]}).status_code == 404


def test_an_exported_box_only_lets_you_change_its_shelf(
    client: TestClient, session: Session, garage: Garage
) -> None:
    item = ready_item(session, garage)
    url = f"/items/{item.id}"
    export(client, item)

    assert client.patch(url, json={"title": "x"}).status_code == 409
    assert client.patch(url, json={"shelf": "B2"}).json()["shelf"] == "B2"


def test_a_box_needs_the_fields_ebay_requires(
    client: TestClient, session: Session, garage: Garage
) -> None:
    url = f"/items/{ready_item(session, garage).id}"

    moved = client.patch(url, json={"category_id": "11197"}).json()
    assert (moved["status"], moved["missing"]) == ("scanned", ["Compatible Brand"])

    typed = {"Compatible Brand": "for hp", "Not a field": "x"}
    filled = client.patch(url, json={"specifics": typed}).json()
    assert (filled["status"], filled["specifics"]) == ("ready", {"Compatible Brand": "For HP"})

    assert client.patch(url, json={"category_id": "112529"}).json()["specifics"] == {}


def test_ebay_fields_are_looked_up_by_category(client: TestClient) -> None:
    category = client.get("/categories/11197").json()

    assert category["required"] == ["Compatible Brand"]
    assert "For HP" in category["suggestions"]["Compatible Brand"]
    headphones = client.get("/categories/112529").json()
    assert headphones["path"].endswith("> Headphones")
    assert (headphones["required"], headphones["suggestions"]) == ([], {})
    assert client.get("/categories/nope").status_code == 404
