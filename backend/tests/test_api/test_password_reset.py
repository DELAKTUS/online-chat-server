import hashlib
import logging
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.core.config import settings
from app.core.rate_limit import RateLimiter
from app.core.security import password_hash, token_digest
from app.main import app
from app.models.password_reset import PasswordReset
from app.repositories.password_reset import password_reset_repository
from app.repositories.user import user_repository
from app.repositories.user_session import user_session_repository
from app.services.auth import auth_service
from app.services.mail_client import MailUnavailable, mail_client

REQUEST_URL = "/api/v1/auth/password-reset/request"
CONFIRM_URL = "/api/v1/auth/password-reset/confirm"
INVALID = "Reset link is invalid or has expired"


@pytest.fixture
def send_reset():
    with patch.object(mail_client, "send_reset", new_callable=AsyncMock) as mock:
        yield mock


def token_of(send_reset) -> str:
    return send_reset.await_args.kwargs["link"].split("#token=")[1]


def digest_of(send_reset) -> str:
    return hashlib.sha256(token_of(send_reset).encode()).hexdigest()


async def rows_of(db, user_id: int) -> list[PasswordReset]:
    return list(await db.scalars(select(PasswordReset).where(PasswordReset.user_id == user_id)))


async def test_known_email_in_any_case_stores_hashed_token_and_mails_link(
    client, db, user, send_reset
):
    response = await client.post(REQUEST_URL, json={"email": "Alice@Example.com"})

    assert response.status_code == 202
    assert response.json() == {"inbox_url": "/mailpit/"}
    [row] = await rows_of(db, user.id)
    assert row.expires_at - row.created_at == timedelta(hours=1)
    send_reset.assert_awaited_once()
    assert send_reset.await_args.kwargs["to"] == "alice@example.com"
    link = send_reset.await_args.kwargs["link"]
    assert link.startswith("http://localhost:8080/reset-password#token=")
    assert row.token_hash == digest_of(send_reset)


async def test_known_email_answers_before_any_token_is_written(client, db, user):
    with patch.object(auth_service, "issue_reset_token", new_callable=AsyncMock) as issue:
        response = await client.post(REQUEST_URL, json={"email": user.email})

    assert response.status_code == 202
    issue.assert_awaited_once_with(user.id, user.email)
    assert await rows_of(db, user.id) == []


async def test_unknown_email_gets_the_same_answer_without_row_or_mail(client, db, send_reset):
    response = await client.post(REQUEST_URL, json={"email": "nobody@example.com"})

    assert response.status_code == 202
    assert response.json() == {"inbox_url": "/mailpit/"}
    assert await db.scalar(select(func.count()).select_from(PasswordReset)) == 0
    send_reset.assert_not_awaited()


async def test_inbox_url_follows_the_configured_setting(client, send_reset, monkeypatch):
    monkeypatch.setattr(settings, "MAIL_INBOX_URL", "/inbox/")

    response = await client.post(REQUEST_URL, json={"email": "nobody@example.com"})

    assert response.json() == {"inbox_url": "/inbox/"}


@pytest.mark.parametrize("email", ["alice@example.com", "nobody@example.com"])
async def test_inbox_url_is_null_when_smtp_server_is_configured(
    client, user, send_reset, monkeypatch, email
):
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")

    response = await client.post(REQUEST_URL, json={"email": email})

    assert response.status_code == 202
    assert response.json() == {"inbox_url": None}


async def test_second_request_replaces_the_first_token(client, db, user, send_reset):
    await client.post(REQUEST_URL, json={"email": user.email})
    first = digest_of(send_reset)
    await client.post(REQUEST_URL, json={"email": user.email})

    [row] = await rows_of(db, user.id)
    assert row.token_hash != first
    assert row.token_hash == digest_of(send_reset)


async def test_fourth_request_within_window_is_limited(client, user, send_reset):
    statuses = [
        (await client.post(REQUEST_URL, json={"email": user.email})).status_code for _ in range(3)
    ]
    response = await client.post(REQUEST_URL, json={"email": "ALICE@example.com"})

    assert statuses == [202, 202, 202]
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0
    assert send_reset.await_count == 3


async def test_unknown_email_requests_are_limited_too(client, send_reset):
    for _ in range(3):
        await client.post(REQUEST_URL, json={"email": "nobody@example.com"})
    response = await client.post(REQUEST_URL, json={"email": "nobody@example.com"})

    assert response.status_code == 429


async def test_reset_budget_is_per_client_ip_and_email(client, send_reset):
    for _ in range(3):
        await client.post(REQUEST_URL, json={"email": "nobody@example.com"})

    async with AsyncClient(
        transport=ASGITransport(app=app, client=("10.0.0.9", 50000)), base_url="http://test"
    ) as elsewhere:
        other_ip = await elsewhere.post(REQUEST_URL, json={"email": "nobody@example.com"})
    other_email = await client.post(REQUEST_URL, json={"email": "other@example.com"})

    assert other_ip.status_code == 202
    assert other_email.status_code == 202


async def test_reset_requests_are_limited_per_client_ip_across_emails(client, monkeypatch):
    monkeypatch.setattr(auth_service, "anonymous_limiter", RateLimiter(2, 900))

    statuses = [
        (await client.post(REQUEST_URL, json={"email": f"nobody{n}@example.com"})).status_code
        for n in range(3)
    ]

    assert statuses == [202, 202, 429]


async def test_mail_outage_still_answers_202_and_logs_no_secret(client, user, send_reset, caplog):
    send_reset.side_effect = MailUnavailable
    caplog.set_level(logging.WARNING)

    response = await client.post(REQUEST_URL, json={"email": user.email})

    assert response.status_code == 202
    assert any(r.levelno == logging.WARNING for r in caplog.records)
    assert send_reset.await_args.kwargs["link"] not in caplog.text
    assert token_of(send_reset) not in caplog.text
    assert user.email not in caplog.text


async def insert_token(db, user_id: int, token: str, expires_at=None) -> None:
    await password_reset_repository.create(
        db,
        obj_in={
            "user_id": user_id,
            "token_hash": token_digest(token),
            "expires_at": func.now() + timedelta(hours=1) if expires_at is None else expires_at,
        },
    )
    await db.commit()


async def sign_in(email: str, password: str) -> AsyncClient:
    http = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    response = await http.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return http


async def test_confirm_sets_password_ends_sessions_and_spares_other_users(
    client, signed_in_client, db, user
):
    bob = await user_repository.create(
        db,
        obj_in={
            "email": "bob@example.com",
            "username": "bob",
            "password_hash": password_hash.hash("bobs-password-1"),
        },
    )
    await db.commit()
    bob_client = await sign_in("bob@example.com", "bobs-password-1")
    await insert_token(db, user.id, "reset-token-1")
    await insert_token(db, bob.id, "bobs-reset-token")

    response = await client.post(
        CONFIRM_URL, json={"token": "reset-token-1", "new_password": "new-password-1"}
    )

    assert response.status_code == 204
    assert (await signed_in_client.get("/api/v1/users/me")).status_code == 401
    assert (await bob_client.get("/api/v1/users/me")).status_code == 200
    assert await rows_of(db, user.id) == []
    assert len(await rows_of(db, bob.id)) == 1
    assert (
        await client.post(
            "/api/v1/auth/login", json={"email": user.email, "password": "correct-horse-battery"}
        )
    ).status_code == 401
    assert (
        await client.post(
            "/api/v1/auth/login", json={"email": user.email, "password": "new-password-1"}
        )
    ).status_code == 200
    await bob_client.aclose()


async def test_confirm_closes_every_socket_of_the_user(
    client, signed_in_client, other_client, db, user, ws_connect
):
    sockets = []
    for http in (signed_in_client, other_client):
        socket = await ws_connect(http.cookies["session"])
        assert (await socket.recv())["type"] == "websocket.accept"
        sockets.append(socket)
    await insert_token(db, user.id, "reset-token-1")

    response = await client.post(
        CONFIRM_URL, json={"token": "reset-token-1", "new_password": "new-password-1"}
    )

    assert response.status_code == 204
    for socket in sockets:
        closed = await socket.recv()
        assert (closed["type"], closed["code"]) == ("websocket.close", 4401)
        await socket.disconnect()


async def test_token_works_only_once(client, db, user):
    await insert_token(db, user.id, "reset-token-1")
    body = {"token": "reset-token-1", "new_password": "new-password-1"}

    first = await client.post(CONFIRM_URL, json=body)
    second = await client.post(CONFIRM_URL, json=body)

    assert first.status_code == 204
    assert second.status_code == 404
    assert second.json()["detail"] == INVALID


async def test_confirm_is_limited_per_client_ip(client, monkeypatch):
    monkeypatch.setattr(auth_service, "anonymous_limiter", RateLimiter(2, 900))
    body = {"token": "x" * 43, "new_password": "tr0ub4dor-and-3"}

    statuses = [(await client.post(CONFIRM_URL, json=body)).status_code for _ in range(3)]

    assert statuses == [404, 404, 429]


async def test_unknown_token_is_refused_before_any_hashing(client):
    with patch("app.services.auth.hash_password", new_callable=AsyncMock) as hashing:
        response = await client.post(
            CONFIRM_URL, json={"token": "x" * 43, "new_password": "tr0ub4dor-and-3"}
        )

    assert response.status_code == 404
    hashing.assert_not_awaited()


@pytest.mark.parametrize("age", ["-1 second", "0 seconds"])
async def test_expired_token_is_refused(client, db, user, age):
    expires_at = func.now() + timedelta(seconds=int(age.split()[0]))
    await insert_token(db, user.id, "reset-token-1", expires_at)

    response = await client.post(
        CONFIRM_URL, json={"token": "reset-token-1", "new_password": "new-password-1"}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == INVALID


async def test_unknown_token_is_refused_with_404(client, user):
    response = await client.post(
        CONFIRM_URL, json={"token": "nope", "new_password": "new-password-1"}
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"token": "", "new_password": "new-password-1"},
        {"token": "reset-token-1", "new_password": "1234567"},
    ],
)
async def test_invalid_input_is_refused_with_422(client, db, user, body):
    await insert_token(db, user.id, "reset-token-1")

    response = await client.post(CONFIRM_URL, json=body)

    assert response.status_code == 422
    assert len(await rows_of(db, user.id)) == 1


async def test_user_without_sessions_can_confirm(client, db, user):
    await insert_token(db, user.id, "reset-token-1")

    response = await client.post(
        CONFIRM_URL, json={"token": "reset-token-1", "new_password": "new-password-1"}
    )

    assert response.status_code == 204
    assert await user_session_repository.count_active_by_user(db, user_id=user.id) == 0


async def test_only_the_newest_link_works_after_two_requests(client, db, user, send_reset):
    await client.post(REQUEST_URL, json={"email": user.email})
    old = token_of(send_reset)
    await client.post(REQUEST_URL, json={"email": user.email})
    new = token_of(send_reset)

    stale = await client.post(CONFIRM_URL, json={"token": old, "new_password": "new-password-1"})
    fresh = await client.post(CONFIRM_URL, json={"token": new, "new_password": "new-password-1"})

    assert stale.status_code == 404
    assert fresh.status_code == 204
