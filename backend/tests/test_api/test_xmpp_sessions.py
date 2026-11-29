import logging
from unittest.mock import call

import pytest
from sqlalchemy import func, select

from app.models.user import User
from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_password_reset import CONFIRM_URL, insert_token
from tests.test_api.test_sessions import SESSIONS_URL
from tests.test_api.test_users import LOGIN_URL, NEW_PASSWORD, change_password, delete_account
from tests.test_services.test_friendship import delete_call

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


def unregister_call(username: str):
    return call("unregister", {"user": username, "host": "a.chat.test"})


def remove_mam_call(username: str):
    return call("remove_mam_for_user", {"user": username, "host": "a.chat.test"})


def list_call(contact: str):
    return call(
        "process_rosteritems",
        {"action": "list", "subs": "any", "asks": "any", "users": "any", "contacts": contact},
    )


def roster_answers(owners: list[str], fail: str | None = None):
    async def answer(command, args):
        if command == fail:
            raise XmppUnavailable(command)
        if command == "process_rosteritems":
            return [{"user": owner, "contact": "alice@a.chat.test"} for owner in owners]
        return 0

    return answer


async def test_deleting_the_account_unregisters_and_drops_other_users_roster_items(
    signed_in_client, xmpp_calls
):
    xmpp_calls.side_effect = roster_answers(["bob@a.chat.test"])

    response = await delete_account(signed_in_client)

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == [
        unregister_call("alice"),
        remove_mam_call("alice"),
        list_call("alice@a.chat.test"),
        delete_call("bob", "alice"),
    ]


async def test_roster_items_owned_on_other_domains_are_left_alone(signed_in_client, xmpp_calls):
    xmpp_calls.side_effect = roster_answers(
        ["carol@gw.a.chat.test", "dave@b.chat.test", "bob@a.chat.test"]
    )

    await delete_account(signed_in_client)

    assert xmpp_calls.await_args_list[3:] == [delete_call("bob", "alice")]


async def test_a_failed_unregister_does_not_skip_the_roster_cleanup(signed_in_client, xmpp_calls):
    xmpp_calls.side_effect = roster_answers(["bob@a.chat.test"], fail="unregister")

    response = await delete_account(signed_in_client)

    assert response.status_code == 204
    assert xmpp_calls.await_args_list[1:] == [
        remove_mam_call("alice"),
        list_call("alice@a.chat.test"),
        delete_call("bob", "alice"),
    ]


async def test_a_failed_archive_removal_does_not_fail_the_deletion_or_skip_the_roster_cleanup(
    signed_in_client, xmpp_calls
):
    xmpp_calls.side_effect = roster_answers(["bob@a.chat.test"], fail="remove_mam_for_user")

    response = await delete_account(signed_in_client)

    assert response.status_code == 204
    assert xmpp_calls.await_args_list[2:] == [
        list_call("alice@a.chat.test"),
        delete_call("bob", "alice"),
    ]


async def test_the_deletion_answers_when_every_ejabberd_call_fails(
    signed_in_client, db, user, xmpp_calls
):
    xmpp_calls.side_effect = XmppUnavailable("down")

    response = await delete_account(signed_in_client)

    assert response.status_code == 204
    assert await db.scalar(select(func.count()).where(User.id == user.id)) == 0


async def test_a_wrong_password_makes_no_ejabberd_call(signed_in_client, xmpp_calls):
    response = await delete_account(signed_in_client, "wrong-password")

    assert response.status_code == 403
    assert xmpp_calls.await_args_list == []
