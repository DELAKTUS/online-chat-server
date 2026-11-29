from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.services.auth import auth_service
from app.services.session import session_service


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
