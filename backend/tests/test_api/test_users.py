from datetime import timedelta

import pytest
from sqlalchemy import func, update

from app.models.user_session import UserSession

ME_URL = "/api/v1/users/me"


async def test_me_returns_the_signed_in_user(signed_in_client):
    response = await signed_in_client.get(ME_URL)

    assert response.status_code == 200
    assert response.json()["username"] == "alice"


async def test_me_without_cookie_is_refused(client):
    response = await client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_me_with_unknown_token_is_refused(client):
    response = await client.get(ME_URL, headers={"Cookie": "session=bogus"})

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


@pytest.mark.parametrize(
    "expires_at",
    [func.now() - timedelta(seconds=1), func.now()],
    ids=["past", "exactly-now"],
)
async def test_me_with_expired_session_is_refused(signed_in_client, db, expires_at):
    await db.execute(update(UserSession).values(expires_at=expires_at))

    response = await signed_in_client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}
