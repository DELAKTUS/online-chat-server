import hashlib
import logging
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.password_reset import PasswordReset
from app.services.mail_client import MailUnavailable, mail_client

REQUEST_URL = "/api/v1/auth/password-reset/request"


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


async def test_unknown_email_gets_the_same_answer_without_row_or_mail(client, db, send_reset):
    response = await client.post(REQUEST_URL, json={"email": "nobody@example.com"})

    assert response.status_code == 202
    assert response.json() == {"inbox_url": "/mailpit/"}
    assert await db.scalar(select(func.count()).select_from(PasswordReset)) == 0
    send_reset.assert_not_awaited()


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


async def test_mail_outage_still_answers_202_and_logs_no_secret(client, user, send_reset, caplog):
    send_reset.side_effect = MailUnavailable
    caplog.set_level(logging.WARNING)

    response = await client.post(REQUEST_URL, json={"email": user.email})

    assert response.status_code == 202
    assert any(r.levelno == logging.WARNING for r in caplog.records)
    assert send_reset.await_args.kwargs["link"] not in caplog.text
    assert token_of(send_reset) not in caplog.text
    assert user.email not in caplog.text
