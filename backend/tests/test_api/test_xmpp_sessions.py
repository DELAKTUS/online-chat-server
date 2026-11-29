import logging
from unittest.mock import call

import pytest

from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_password_reset import CONFIRM_URL, insert_token
from tests.test_api.test_sessions import SESSIONS_URL
from tests.test_api.test_users import LOGIN_URL, NEW_PASSWORD, change_password

LOGOUT_URL = "/api/v1/auth/logout"


async def change(client, other_client):
    return await change_password(client)


async def sign_out(client, other_client):
    return await client.post(LOGOUT_URL)


async def end_other_session(client, other_client):
    items = (await client.get(SESSIONS_URL)).json()["items"]
    other_id = next(item["id"] for item in items if not item["is_current"])
    return await client.delete(f"{SESSIONS_URL}{other_id}")


async def test_reset_kicks_the_user_from_jabber(client, db, user, xmpp_calls):
    await insert_token(db, user.id, "reset-token-1")

    response = await client.post(
        CONFIRM_URL, json={"token": "reset-token-1", "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == [
        call("kick_user", {"user": "alice", "host": "a.chat.test"})
    ]


async def test_reset_still_answers_when_the_kick_fails(client, db, user, xmpp_calls, caplog):
    xmpp_calls.side_effect = XmppUnavailable("down")
    await insert_token(db, user.id, "reset-token-1")

    with caplog.at_level(logging.WARNING):
        response = await client.post(
            CONFIRM_URL, json={"token": "reset-token-1", "new_password": NEW_PASSWORD}
        )
    signed_in = await client.post(LOGIN_URL, json={"email": user.email, "password": NEW_PASSWORD})

    assert response.status_code == 204
    assert signed_in.status_code == 200
    assert "Post-commit step failed" in caplog.text


@pytest.mark.parametrize(
    "act", [change, sign_out, end_other_session], ids=["change", "sign-out", "end-session"]
)
async def test_web_session_actions_leave_jabber_connections_alone(
    signed_in_client, other_client, xmpp_calls, act
):
    response = await act(signed_in_client, other_client)

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == []
