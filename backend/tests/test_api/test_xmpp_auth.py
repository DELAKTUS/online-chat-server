import pytest

import app.services.auth as auth_module
from app.core.config import settings
from app.core.security import DUMMY_HASH, verify_password

AUTH_URL = "/internal/xmpp/auth"
SECRET = {"X-Xmpp-Auth-Secret": settings.XMPP_AUTH_SECRET}
PASSWORD = "correct-horse-battery"


@pytest.fixture
def verify_spy(monkeypatch):
    calls: list[tuple[str, str]] = []

    async def spy(password: str, hashed: str) -> bool:
        calls.append((password, hashed))
        return await verify_password(password, hashed)

    monkeypatch.setattr(auth_module, "verify_password", spy)
    return calls


async def ask(client, username: str, password: str = "", op: str = "auth", headers=SECRET):
    return await client.post(
        AUTH_URL,
        json={"op": op, "username": username, "password": password},
        headers=headers,
    )


async def test_auth_accepts_web_password(client, user):
    response = await ask(client, "alice", PASSWORD)

    assert response.status_code == 200
    assert response.json() == {"result": True}


async def test_auth_rejects_wrong_password(client, user):
    response = await ask(client, "alice", "wrong-password-here")

    assert response.status_code == 200
    assert response.json() == {"result": False}


async def test_auth_matches_username_lowercased(client, user):
    response = await ask(client, "Alice", PASSWORD)

    assert response.json() == {"result": True}


async def test_auth_unknown_user_verifies_dummy_hash(client, user, verify_spy):
    response = await ask(client, "nobody", PASSWORD)

    assert response.json() == {"result": False}
    assert verify_spy == [(PASSWORD, DUMMY_HASH)]


@pytest.mark.parametrize("headers", [{}, {"X-Xmpp-Auth-Secret": "wrong"}])
async def test_auth_without_secret_is_forbidden(client, user, verify_spy, headers):
    response = await ask(client, "alice", PASSWORD, headers=headers)

    assert response.status_code == 403
    assert verify_spy == []


async def test_internal_route_is_not_in_public_schema(client):
    response = await client.get("/api/v1/openapi.json")

    assert not [path for path in response.json()["paths"] if path.startswith("/internal")]
