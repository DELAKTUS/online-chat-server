import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

import app.services.auth as auth_module
from app.core.config import settings
from app.core.security import DUMMY_HASH, verify_password
from app.models.user import User
from app.services.auth import auth_service

AUTH_URL = "/internal/xmpp/auth"
LOGIN_URL = "/api/v1/auth/login"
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


async def test_sixth_attempt_after_five_failures_is_blocked_without_hashing(
    client, user, verify_spy
):
    for _ in range(5):
        assert (await ask(client, "alice", "wrong-password-here")).json() == {"result": False}

    response = await ask(client, "alice", PASSWORD)

    assert response.json() == {"result": False}
    assert len(verify_spy) == 5


async def test_success_clears_the_failure_count(client, user):
    for _ in range(4):
        await ask(client, "alice", "wrong-password-here")
    assert (await ask(client, "alice", PASSWORD)).json() == {"result": True}
    for _ in range(4):
        await ask(client, "alice", "wrong-password-here")

    response = await ask(client, "alice", PASSWORD)

    assert response.json() == {"result": True}


async def test_jabber_failures_do_not_touch_web_sign_in(client, user):
    for _ in range(5):
        await ask(client, "alice", "wrong-password-here")

    response = await client.post(LOGIN_URL, json={"email": user.email, "password": PASSWORD})

    assert response.status_code == 200
    assert auth_service.login_limiter.stamps == {}


async def test_busy_hash_pool_answers_503_and_refunds_the_attempt(client, user, monkeypatch):
    async def busy(password: str, hashed: str) -> bool:
        raise HTTPException(status_code=503, detail="Server is busy. Try again shortly.")

    monkeypatch.setattr(auth_module, "verify_password", busy)

    response = await ask(client, "alice", PASSWORD)

    assert response.status_code == 503
    assert "xmpp|alice" not in auth_service.xmpp_limiter.stamps


@pytest.mark.parametrize(
    ("op", "username", "expected"),
    [
        ("isuser", "alice", True),
        ("isuser", "nobody", False),
        ("removeuser", "alice", False),
        ("removeuser", "nobody", True),
    ],
)
async def test_account_questions_answer_from_users_without_hashing(
    client, user, verify_spy, op, username, expected
):
    response = await ask(client, username, op=op)

    assert response.json() == {"result": expected}
    assert verify_spy == []


@pytest.mark.parametrize("op", ["setpass", "tryregister"])
async def test_write_ops_are_rejected_and_write_nothing(client, user, db, op):
    before = await db.scalar(select(func.count(User.id)))

    response = await ask(client, "mallory", "some-new-password", op=op)

    assert response.status_code == 422
    assert await db.scalar(select(func.count(User.id))) == before
    assert await db.scalar(select(User.id).where(User.username == "mallory")) is None
