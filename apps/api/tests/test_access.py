import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from garage_ebay.config import get_settings
from garage_ebay.main import app
from garage_ebay.models import Item, Member, Role
from garage_ebay.services import auth

ISSUER = "https://example.clerk.accounts.dev"
OWNER = "owner@example.com"
DAD = "dad@example.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def clerk(isolated: None, monkeypatch: pytest.MonkeyPatch) -> None:
    keys = SimpleNamespace(get_signing_key_from_jwt=lambda _: SimpleNamespace(key=KEY.public_key()))
    monkeypatch.setattr(auth, "signing_keys", lambda _: keys)
    for name, value in {"auth": "clerk", "clerk_issuer": ISSUER, "owner_email": OWNER}.items():
        monkeypatch.setattr(get_settings(), name, value)


def token(email: str | None, key: rsa.RSAPrivateKey = KEY, **changes: object) -> dict[str, str]:
    claims = {
        "sub": "user_1",
        "iss": ISSUER,
        "azp": "http://localhost:3000",
        "exp": time.time() + 60,
        "email": email,
        **changes,
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, key, algorithm='RS256')}"}


@pytest.fixture
def dad(session: Session) -> Member:
    member = Member(email=DAD, role=Role.VIEWER)
    session.add(member)
    session.commit()
    return member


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


def test_the_cookie_works_for_photos_and_downloads(client: TestClient) -> None:
    client.cookies.set("__session", token(OWNER)["Authorization"].removeprefix("Bearer "))

    assert client.get("/me").json() == {"email": OWNER, "role": "admin"}


def test_a_login_without_access_sees_nothing(client: TestClient) -> None:
    assert client.get("/items", headers=token("stranger@example.com")).status_code == 403


def test_a_viewer_can_look_but_not_change(client: TestClient, dad: Member, item: Item) -> None:
    headers = token(DAD)

    assert client.get(f"/items/{item.id}", headers=headers).status_code == 200
    change = client.patch(f"/items/{item.id}", headers=headers, json={"title": "Lamp"})
    assert change.status_code == 403
    assert client.get("/members", headers=headers).status_code == 403


def test_an_editor_can_change_boxes_but_not_people(
    client: TestClient, session: Session, dad: Member, item: Item
) -> None:
    dad.role = Role.EDITOR
    session.commit()
    headers = token("Dad@Example.com")

    change = client.patch(f"/items/{item.id}", headers=headers, json={"title": "Lamp"})
    assert change.status_code == 200
    promote = client.put("/members", headers=headers, json={"email": DAD, "role": "admin"})
    assert promote.status_code == 403


def test_the_owner_manages_people(client: TestClient) -> None:
    headers = token(OWNER)
    for role in ("viewer", "editor"):
        client.put("/members", headers=headers, json={"email": "Dad@Example.com", "role": role})

    assert client.get("/members", headers=headers).json() == [{"email": DAD, "role": "editor"}]
    assert client.delete(f"/members/{DAD}", headers=headers).status_code == 204
    assert client.get("/items", headers=token(DAD)).status_code == 403


def test_missing_setup_locks_everyone_out(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.get("/items", headers=token(None)).status_code == 503
    monkeypatch.setattr(get_settings(), "clerk_issuer", None)
    assert client.get("/items", headers=token(OWNER)).status_code == 503


def test_local_mode_needs_no_login(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "auth", "local")

    assert client.get("/me").json() == {"email": "this computer", "role": "admin"}
