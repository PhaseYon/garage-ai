import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.main import app
from garage_ebay.models import Garage, Item, RateLimit, Role
from garage_ebay.services import auth, limits
from garage_ebay.services.garages import save_person, start_garage
from tests.conftest import add_item, export, jpeg, ready_item, upload

ISSUER = "https://example.clerk.accounts.dev"
OWNER = "owner@example.com"
DAD = "dad@example.com"
MIA = "mia@example.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def clerk(isolated: None, monkeypatch: pytest.MonkeyPatch) -> None:
    keys = SimpleNamespace(get_signing_key_from_jwt=lambda _: SimpleNamespace(key=KEY.public_key()))
    monkeypatch.setattr(auth, "signing_keys", lambda _: keys)
    for name, value in {"auth": "clerk", "clerk_issuer": ISSUER, "owner_email": OWNER}.items():
        monkeypatch.setattr(get_settings(), name, value)


def token(
    email: str | None, key: rsa.RSAPrivateKey = KEY, garage: Garage | None = None, **changes: object
) -> dict[str, str]:
    claims = {
        "sub": "user_1",
        "iss": ISSUER,
        "azp": "http://localhost:3000",
        "exp": time.time() + 60,
        "email": email,
        **changes,
    }
    headers = {"Authorization": f"Bearer {jwt.encode(claims, key, algorithm='RS256')}"}
    return headers | ({"X-Garage": str(garage.id)} if garage else {})


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    emails: list[str] = []

    def post(url: str, *, json: dict[str, str], **_: object) -> httpx.Response:
        assert url == "https://api.clerk.com/v1/invitations"
        assert json["redirect_url"] == "http://localhost:3000/join"
        emails.append(json["email_address"])
        return httpx.Response(200)

    monkeypatch.setattr(get_settings(), "clerk_secret_key", "test-key")
    monkeypatch.setattr(httpx, "post", post)
    yield emails


def test_every_route_needs_a_login(client: TestClient) -> None:
    paths = app.openapi()["paths"]
    assert "/items/{item_id}" in paths
    for path, methods in paths.items():
        for method in methods:
            assert client.request(method, path).status_code == 401, (method, path)


@pytest.mark.parametrize(
    "headers",
    [
        token(OWNER, key=OTHER_KEY),
        token(OWNER, exp=time.time() - 60),
        token(OWNER, iss="https://evil.example.com"),
        token(OWNER, azp="https://evil.example.com"),
        token(OWNER, sts="pending"),
        {"Authorization": "Bearer " + jwt.encode({"email": OWNER}, "", algorithm="none")},
    ],
)
def test_bad_tokens_are_refused(client: TestClient, headers: dict[str, str]) -> None:
    assert client.get("/items", headers=headers).status_code == 401


def test_the_owner_gets_a_garage_at_the_first_login(client: TestClient) -> None:
    client.cookies.set("__session", token(OWNER)["Authorization"].removeprefix("Bearer "))

    me = client.get("/me").json()

    assert (me["email"], me["starts_garages"], me["has_logins"]) == (OWNER, True, True)
    assert [(mine["role"], mine["garage"]["name"]) for mine in me["garages"]] == [
        ("admin", "My garage")
    ]
    assert client.get("/me").json() == me


def test_a_login_without_a_garage_sees_nothing(client: TestClient) -> None:
    assert client.get("/me", headers=token("stranger@example.com")).status_code == 403
    assert client.get("/items", headers=token("stranger@example.com")).status_code == 403


def test_one_garage_never_reaches_into_another(
    client: TestClient, session: Session, garage: Garage
) -> None:
    hers = start_garage(session, "Mia's garage", MIA).garage
    box = ready_item(session, garage)
    photo = box.photos[0].id
    exported = ready_item(session, garage, title="Lamp")
    made = export(client, exported, headers=token(OWNER)).json()
    mine = add_item(session, hers, title="Mine")
    headers = token(MIA)

    attempts = [
        ("GET", f"/items/{box.id}", None),
        ("PATCH", f"/items/{box.id}", {"title": "Taken"}),
        ("POST", f"/items/{box.id}/research", {"product_name": "Taken"}),
        ("POST", f"/items/{box.id}/retry", None),
        ("POST", f"/items/{box.id}/retry/use", None),
        ("POST", f"/items/{box.id}/photos", {"upload_id": str(box.id)}),
        ("DELETE", f"/photos/{photo}", None),
        ("POST", "/items/status", {"ids": [str(mine.id), str(box.id)], "status": "ready"}),
        ("POST", "/items/archive", {"ids": [str(box.id)], "archived": True}),
        ("POST", "/items/delete", {"ids": [str(box.id)]}),
        ("POST", "/exports", {"ids": [str(box.id)]}),
        ("GET", f"/exports/{made['id']}/file", None),
        ("DELETE", f"/exports/{made['id']}", None),
    ]
    for method, path, body in attempts:
        response = client.request(method, path, headers=headers, json=body)
        assert response.status_code == 404, (method, path)
    copied = {"id": str(box.id), "product_name": "x"}
    assert client.post("/items/scan", headers=headers, json=copied).status_code == 409
    assert client.get("/items", headers=token(MIA, garage=garage)).status_code == 403
    assert [item["id"] for item in client.get("/items", headers=headers).json()] == [str(mine.id)]
    assert client.get("/exports", headers=headers).json() == []
    assert [p["email"] for p in client.get("/members", headers=headers).json()] == [MIA]
    assert (
        client.post("/items/scan", headers=headers, json={"product_name": "x"}).json()["number"]
        == 2
    )


def test_the_header_picks_the_garage(client: TestClient, session: Session, garage: Garage) -> None:
    add_item(session, garage)
    hers = start_garage(session, "Mia's garage", MIA).garage
    save_person(session, garage, MIA, Role.VIEWER)

    def count(garage: Garage | None) -> int:
        return len(client.get("/items", headers=token(MIA, garage=garage)).json())

    assert (count(None), count(hers), count(garage)) == (0, 0, 1)
    scan = {"product_name": "HP 653957-001"}
    looking = token(MIA, garage=garage)
    assert client.post("/items/scan", headers=looking, json=scan).status_code == 403
    assert client.post("/items/scan", headers=token(MIA), json=scan).status_code == 201
    mine = client.get("/me", headers=token(MIA)).json()["garages"]
    assert [found["garage"]["name"] for found in mine] == ["Mia's garage", "Test garage"]


def test_a_viewer_can_look_but_not_change(
    client: TestClient, session: Session, garage: Garage, item: Item
) -> None:
    save_person(session, garage, DAD, Role.VIEWER)
    headers = token(DAD)

    assert client.get(f"/items/{item.id}", headers=headers).status_code == 200
    change = client.patch(f"/items/{item.id}", headers=headers, json={"title": "Lamp"})
    assert change.status_code == 403
    assert client.get("/members", headers=headers).status_code == 403


def test_an_editor_can_change_boxes_but_only_an_owner_exports(
    client: TestClient, session: Session, garage: Garage, item: Item
) -> None:
    save_person(session, garage, DAD, Role.EDITOR)
    headers = token("Dad@Example.com")
    ready = ready_item(session, garage)

    change = client.patch(f"/items/{item.id}", headers=headers, json={"title": "Lamp"})
    assert change.status_code == 200
    promote = client.put("/members", headers=headers, json={"email": DAD, "role": "admin"})
    assert promote.status_code == 403
    assert client.patch("/garage", headers=headers, json={"name": "Dad's"}).status_code == 403
    assert client.post("/garages", headers=headers, json={"name": "Dad's"}).status_code == 403
    assert export(client, ready, headers=headers).status_code == 403
    made = export(client, ready, headers=token(OWNER)).json()
    assert client.get(f"/exports/{made['id']}/file", headers=headers).status_code == 200
    assert client.delete(f"/exports/{made['id']}", headers=headers).status_code == 403


def test_an_owner_invites_people(client: TestClient, garage: Garage, sent: list[str]) -> None:
    headers = token(OWNER)
    person = {"email": "Dad@Example.com", "role": "viewer"}

    def people() -> list[tuple[str, str, bool]]:
        found = client.get("/members", headers=headers).json()
        return [(p["email"], p["role"], bool(p["joined_at"])) for p in found]

    invited = client.put("/members", headers=headers, json={**person, "invite": True})
    assert (invited.json(), sent) == ({"emailed": True}, [DAD])
    assert people() == [(OWNER, "admin", True), (DAD, "viewer", False)]

    client.get("/items", headers=token(DAD))
    changed = client.put("/members", headers=headers, json={**person, "role": "editor"})
    assert (changed.json(), len(sent)) == ({"emailed": None}, 1)
    assert people()[1] == (DAD, "editor", True)

    assert client.delete(f"/members/{DAD}", headers=headers).status_code == 204
    assert client.get("/items", headers=token(DAD)).status_code == 403


def test_a_garage_always_keeps_an_owner(client: TestClient, garage: Garage) -> None:
    headers = token(OWNER)

    assert client.delete(f"/members/{OWNER}", headers=headers).status_code == 409
    demoted = {"email": OWNER, "role": "viewer"}
    assert client.put("/members", headers=headers, json=demoted).status_code == 409
    client.put("/members", headers=headers, json={"email": DAD, "role": "admin"})
    assert client.put("/members", headers=headers, json=demoted).status_code == 200


def test_the_app_owner_gives_someone_their_own_garage(
    client: TestClient, garage: Garage, sent: list[str]
) -> None:
    started = client.post("/garages", headers=token(OWNER), json={"name": "Mia's", "email": MIA})

    assert (started.status_code, started.json(), sent) == (201, {"emailed": True}, [MIA])
    assert len(client.get("/me", headers=token(OWNER)).json()["garages"]) == 1
    [hers] = client.get("/me", headers=token(MIA)).json()["garages"]
    assert (hers["role"], hers["garage"]["name"]) == ("admin", "Mia's")


def test_an_invite_without_a_clerk_key_still_gives_access(
    client: TestClient, garage: Garage
) -> None:
    person = {"email": DAD, "role": "viewer", "invite": True}

    assert client.put("/members", headers=token(OWNER), json=person).json() == {"emailed": False}
    assert client.get("/items", headers=token(DAD)).status_code == 200


def test_limits_refuse_politely_and_reset(
    client: TestClient, session: Session, garage: Garage, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(limits.SCANS, "most", 2)
    headers = token(OWNER)
    scan = {"product_name": "HP 653957-001"}

    codes = [client.post("/items/scan", headers=headers, json=scan).status_code for _ in range(3)]
    refused = client.post("/items/scan", headers=headers, json=scan)

    assert codes == [201, 201, 429]
    assert 86_000 < int(refused.headers["retry-after"]) <= 86_400
    assert "300 boxes" in refused.json()["detail"]
    counter = session.get_one(RateLimit, f"scans:{garage.id}")
    counter.resets_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()
    assert client.post("/items/scan", headers=headers, json=scan).status_code == 201


def test_one_account_cannot_flood_the_api(
    client: TestClient, session: Session, garage: Garage, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_person(session, garage, DAD, Role.VIEWER)
    monkeypatch.setattr(limits.REQUESTS, "most", 2)

    assert [client.get("/items", headers=token(DAD)).status_code for _ in range(3)][-1] == 429
    assert client.get("/items", headers=token(OWNER)).status_code == 200


def test_missing_setup_locks_everyone_out(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.get("/items", headers=token(None)).status_code == 503
    monkeypatch.setattr(get_settings(), "clerk_issuer", None)
    assert client.get("/items", headers=token(OWNER)).status_code == 503


def test_local_mode_needs_no_login(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "auth", "local")

    me = client.get("/me").json()

    assert (me["email"], me["has_logins"], len(me["garages"])) == ("this computer", False, 1)
    assert client.post("/items/scan", json={"labels": [upload(client, jpeg())]}).status_code == 201
