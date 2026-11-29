import logging
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core.config import Settings, settings
from app.models.user import User
from app.repositories.user import user_repository
from app.services.auth import auth_service
from app.services.session import session_service
from tests.test_api.test_users import delete_account


@pytest.mark.parametrize(
    ("keep_signed_in", "lifetime"),
    [
        (False, timedelta(hours=settings.SESSION_SHORT_HOURS)),
        (True, timedelta(days=settings.SESSION_REMEMBER_DAYS)),
    ],
)
async def test_issue_session_flushes_a_resolvable_session_without_committing(
    db, user, monkeypatch, keep_signed_in, lifetime
):
    commits: list[str] = []

    async def spy_commit() -> None:
        commits.append("commit")

    monkeypatch.setattr(db, "commit", spy_commit)

    token = await auth_service.issue_session(
        db, user_id=user.id, user_agent=None, ip="10.0.0.1", keep_signed_in=keep_signed_in
    )

    session = await session_service.resolve(db, token=token)
    now = await db.scalar(select(func.now()))
    assert commits == []
    assert session is not None
    assert session.user_id == user.id
    assert session.client_label == "Unknown browser"
    assert abs(session.expires_at - now - lifetime) < timedelta(seconds=5)


async def test_me_reports_a_regular_user_as_not_admin(signed_in_client):
    response = await signed_in_client.get("/api/v1/users/me")

    assert response.json()["is_admin"] is False


async def test_me_reports_an_admin_user_as_admin(signed_in_client, user, db):
    user.is_admin = True
    await db.flush()

    response = await signed_in_client.get("/api/v1/users/me")

    assert response.json()["is_admin"] is True


def use_admin_settings(monkeypatch, email: str, password: str) -> None:
    configured = Settings(ADMIN_EMAIL=email, ADMIN_PASSWORD=password)
    monkeypatch.setattr(settings, "ADMIN_EMAIL", configured.ADMIN_EMAIL)
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", configured.ADMIN_PASSWORD)


async def sign_in(client, email: str, password: str):
    return await client.post("/api/v1/auth/login", json={"email": email, "password": password})


async def admin_rows(db) -> list[User]:
    return list((await db.scalars(select(User).where(User.username == "admin"))).all())


async def test_ensure_site_admin_creates_the_admin_who_can_sign_in(db, client, monkeypatch):
    use_admin_settings(monkeypatch, "Boss@Chat.Test", "boss-pass-1")

    await auth_service.ensure_site_admin(db)

    [admin] = await admin_rows(db)
    assert admin.email == "boss@chat.test"
    assert admin.is_admin is True
    response = await sign_in(client, "boss@chat.test", "boss-pass-1")
    assert response.status_code == 200
    me = await client.get("/api/v1/users/me")
    assert me.json()["username"] == "admin"
    assert me.json()["is_admin"] is True


async def test_ensure_site_admin_leaves_an_existing_admin_untouched(db, client, monkeypatch):
    use_admin_settings(monkeypatch, "boss@chat.test", "boss-pass-1")
    await auth_service.ensure_site_admin(db)

    use_admin_settings(monkeypatch, "other@chat.test", "other-pass-1")
    await auth_service.ensure_site_admin(db)

    [admin] = await admin_rows(db)
    assert admin.email == "boss@chat.test"
    assert admin.is_admin is True
    assert (await sign_in(client, "boss@chat.test", "boss-pass-1")).status_code == 200
    assert (await sign_in(client, "other@chat.test", "other-pass-1")).status_code == 401


async def test_ensure_site_admin_never_promotes_an_existing_admin_named_user(db, monkeypatch):
    plain = await user_repository.create(
        db, obj_in={"email": "plain@chat.test", "username": "admin", "password_hash": "x"}
    )
    await db.commit()
    use_admin_settings(monkeypatch, "boss@chat.test", "boss-pass-1")

    await auth_service.ensure_site_admin(db)

    await db.refresh(plain)
    assert plain.is_admin is False
    assert [row.email for row in await admin_rows(db)] == ["plain@chat.test"]


async def test_ensure_site_admin_warns_and_creates_nothing_when_the_email_is_taken(
    db, monkeypatch, caplog
):
    await user_repository.create(
        db, obj_in={"email": "boss@chat.test", "username": "zed", "password_hash": "x"}
    )
    await db.commit()
    use_admin_settings(monkeypatch, "boss@chat.test", "boss-pass-1")

    with caplog.at_level(logging.WARNING):
        await auth_service.ensure_site_admin(db)

    assert "Site admin not created: Email already registered" in caplog.messages
    assert await admin_rows(db) == []


async def test_ensure_site_admin_warns_and_creates_nothing_when_the_name_is_retired(
    db, signed_in_user, monkeypatch, caplog
):
    _, http = await signed_in_user("admin")
    assert (await delete_account(http, "correct-horse-battery")).status_code == 204
    use_admin_settings(monkeypatch, "boss@chat.test", "boss-pass-1")

    with caplog.at_level(logging.WARNING):
        await auth_service.ensure_site_admin(db)

    assert "Site admin not created: Username already taken" in caplog.messages
    assert await admin_rows(db) == []
