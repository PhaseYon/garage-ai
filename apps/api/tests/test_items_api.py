"""The item endpoints, end to end through the API against the test database.

Patterns (see conftest.py for how fixtures work):
- `client` sends real HTTP-style requests to the app; `session` lets a test set up or
  inspect database rows directly. Both share one transaction, rolled back after the test.
- Tests follow arrange / act / assert, separated by blank lines: set up, do the one
  thing the name describes, then check the result.
- `scan()` below is the happy-path helper: it scans and fails the test unless the API
  replies 201. Tests that expect an error call `client.post` directly instead.
- Status codes: 201 created, 200 ok, 404 not found, 409 duplicate warning,
  422 invalid input (rejected by validation before any code runs).
"""

import uuid  # random ids for "doesn't exist" cases

import pytest  # test framework
from fastapi.testclient import TestClient  # the API client fixture's type
from sqlalchemy import func, select  # count rows directly in the database
from sqlalchemy.orm import Session  # the database fixture's type

from garage_ebay.models import ACTIVE_STATUSES, Item, ItemStatus

UPC = "012345678905"  # valid UPC-A used throughout
OTHER_UPC = "036000291452"  # a different valid product


def count_items(session: Session) -> int:
    """How many items exist, read straight from the database (not through the API)."""
    return session.scalar(select(func.count()).select_from(Item)) or 0


def scan(client: TestClient, upc: str, *, confirm: bool = False) -> dict[str, object]:
    """Scan a barcode and return the saved item; fails the test unless the reply is 201."""
    response = client.post("/items/scan", json={"upc": upc, "confirm_duplicate": confirm})
    assert response.status_code == 201, response.text  # show the body if it fails
    body: dict[str, object] = response.json()
    return body


# --- scanning --------------------------------------------------------------------------


def test_scan_saves_item_as_scanned(client: TestClient, session: Session) -> None:
    item = scan(client, UPC)

    assert item["upc"] == UPC
    assert item["status"] == "scanned"
    assert item["match_state"] == "pending"
    assert item["price_state"] == "queued"
    assert count_items(session) == 1


def test_scan_trims_spaces_around_barcode(client: TestClient) -> None:
    assert scan(client, f"  {UPC}\n")["upc"] == UPC


@pytest.mark.parametrize("upc", ["012345678904", "1234", "01234567890A", ""])
def test_scan_rejects_invalid_barcode_and_saves_nothing(
    client: TestClient, session: Session, upc: str
) -> None:
    response = client.post("/items/scan", json={"upc": upc})

    assert response.status_code == 422
    assert count_items(session) == 0


# --- duplicate warning -------------------------------------------------------------------


def test_rescan_of_active_barcode_warns_and_saves_nothing(
    client: TestClient, session: Session
) -> None:
    first = scan(client, UPC)

    response = client.post("/items/scan", json={"upc": UPC})

    assert response.status_code == 409
    body = response.json()
    assert [i["id"] for i in body["existing_items"]] == [first["id"]]
    assert count_items(session) == 1


def test_confirmed_rescan_saves_second_item(client: TestClient, session: Session) -> None:
    scan(client, UPC)

    second = scan(client, UPC, confirm=True)

    assert second["upc"] == UPC
    assert count_items(session) == 2


def test_upc_a_and_ean_13_forms_count_as_duplicates(client: TestClient) -> None:
    scan(client, UPC)

    response = client.post("/items/scan", json={"upc": "0" + UPC})

    assert response.status_code == 409


def test_different_barcode_is_not_a_duplicate(client: TestClient) -> None:
    scan(client, UPC)
    scan(client, OTHER_UPC)  # passes if this second scan gets 201


# These two loop over the status list itself, so a status added to models.py is
# tested automatically, whichever group it lands in.
@pytest.mark.parametrize("status", sorted(set(ItemStatus) - ACTIVE_STATUSES))
def test_inactive_item_does_not_trigger_warning(
    client: TestClient, session: Session, status: ItemStatus
) -> None:
    session.add(Item(upc=UPC, status=status))  # put an item in that status directly
    session.commit()

    scan(client, UPC)


@pytest.mark.parametrize("status", sorted(ACTIVE_STATUSES))
def test_every_active_status_triggers_warning(
    client: TestClient, session: Session, status: ItemStatus
) -> None:
    session.add(Item(upc=UPC, status=status))
    session.commit()

    assert client.post("/items/scan", json={"upc": UPC}).status_code == 409


# --- reading ------------------------------------------------------------------------------


def test_get_item_by_id(client: TestClient) -> None:
    item = scan(client, UPC)

    response = client.get(f"/items/{item['id']}")

    assert response.status_code == 200
    assert response.json() == item


def test_get_unknown_item_is_404(client: TestClient) -> None:
    assert client.get(f"/items/{uuid.uuid4()}").status_code == 404


def test_get_item_with_malformed_id_is_422(client: TestClient) -> None:
    assert client.get("/items/not-a-uuid").status_code == 422


def test_list_items_newest_first(client: TestClient) -> None:
    first = scan(client, UPC)
    second = scan(client, OTHER_UPC)

    response = client.get("/items")

    assert response.status_code == 200
    assert [i["id"] for i in response.json()] == [second["id"], first["id"]]


def test_list_items_paginates(client: TestClient) -> None:
    scan(client, UPC)
    newest = scan(client, OTHER_UPC)

    page = client.get("/items", params={"limit": 1}).json()

    assert [i["id"] for i in page] == [newest["id"]]
    assert len(client.get("/items", params={"limit": 1, "offset": 1}).json()) == 1


def test_list_items_rejects_out_of_range_limit(client: TestClient) -> None:
    assert client.get("/items", params={"limit": 0}).status_code == 422
    assert client.get("/items", params={"limit": 201}).status_code == 422
