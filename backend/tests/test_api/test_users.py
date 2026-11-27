from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.models.user_session import UserSession

ME_URL = "/api/v1/users/me"
PASSWORD_URL = "/api/v1/users/me/password"
LOGIN_URL = "/api/v1/auth/login"
OLD_PASSWORD = "correct-horse-battery"
NEW_PASSWORD = "tr0ub4dor-and-3"


async def _sign_in(client, password):
    return await client.post(LOGIN_URL, json={"email": "alice@example.com", "password": password})


async def test_me_returns_the_signed_in_user(signed_in_client):
    response = await signed_in_client.get(ME_URL)

    assert response.status_code == 200
    assert response.json()["username"] == "alice"


async def test_me_returns_a_reserved_username(signed_in_client, user, db):
    user.username = "admin"
    await db.flush()

    response = await signed_in_client.get(ME_URL)

    assert response.status_code == 200
    assert response.json()["username"] == "admin"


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


async def test_change_password_with_wrong_current_is_forbidden_and_changes_nothing(
    signed_in_client,
):
    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": "wrong-password", "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "Current password is incorrect"}
    assert (await _sign_in(signed_in_client, OLD_PASSWORD)).status_code == 200
    assert (await _sign_in(signed_in_client, NEW_PASSWORD)).status_code == 401


async def test_change_password_shorter_than_eight_characters_is_refused(signed_in_client):
    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": "1234567"}
    )

    assert response.status_code == 422
    assert (await _sign_in(signed_in_client, OLD_PASSWORD)).status_code == 200


async def test_change_password_switches_which_password_signs_in(signed_in_client):
    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 204
    assert (await _sign_in(signed_in_client, OLD_PASSWORD)).status_code == 401
    assert (await _sign_in(signed_in_client, NEW_PASSWORD)).status_code == 200


async def test_change_password_keeps_every_session(signed_in_client, other_client, db):
    before = await db.scalar(select(func.count()).select_from(UserSession))

    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": NEW_PASSWORD}
    )

    after = await db.scalar(select(func.count()).select_from(UserSession))
    assert response.status_code == 204
    assert after == before == 2
    assert (await other_client.get(ME_URL)).status_code == 200
    assert (await signed_in_client.get(ME_URL)).status_code == 200


async def test_change_password_without_cookie_is_refused(client):
    response = await client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 401
