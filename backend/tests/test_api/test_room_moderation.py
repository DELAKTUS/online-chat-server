import uuid

import pytest

from app.realtime.hub import hub
from app.repositories.chat_member import chat_member_repository
from app.repositories.room_ban import room_ban_repository
from app.schemas.events import MemberLeft, MemberRef
from tests.test_api.test_room_membership import (
    ROOMS_URL,
    make_room,
    next_event,
    open_socket,
    send,
)


def member_url(chat_id: int, user_id: int, cause: str) -> str:
    return f"{ROOMS_URL}{chat_id}/members/{user_id}?cause={cause}"


async def test_ban_deletes_the_membership_writes_the_ban_and_cuts_bobs_sockets(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    chat_id = await make_room(signed_in_client, "general")
    await next_event(alice_socket)
    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    await next_event(alice_socket)
    await next_event(bob_socket)

    response = await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))

    assert response.status_code == 204
    assert await next_event(bob_socket) == {
        "type": "membership.revoked",
        "membership": {"chat_id": chat_id, "cause": "banned"},
    }
    assert await next_event(alice_socket) == {
        "type": "member.left",
        "member": {"chat_id": chat_id, "user_id": bob.id},
    }
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None
    ban = await room_ban_repository.get(db, (chat_id, bob.id))
    assert ban is not None
    assert ban.banned_by == user.id
    assert (await bob_client.get(f"/api/v1/chats/{chat_id}/messages")).status_code == 403
    posted = await bob_client.post(
        f"/api/v1/chats/{chat_id}/messages", json={"text": "hi", "client_msg_id": str(uuid.uuid4())}
    )
    assert posted.status_code == 403
    assert (await bob_client.get(f"/api/v1/chats/{chat_id}/members")).status_code == 403
    await send(signed_in_client, chat_id, "after")
    hub.publish(f"user:{bob.id}", MemberLeft(member=MemberRef(chat_id=0, user_id=0)))
    assert (await next_event(bob_socket))["type"] == "member.left"
    assert (await next_event(alice_socket))["message"]["text"] == "after"
    rejoin = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    assert rejoin.status_code == 403
    assert rejoin.json()["detail"] == "You are banned from this room"
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_removal_revokes_with_cause_removed_and_still_writes_a_ban(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    bob_socket = await open_socket(ws_connect, bob_client)
    chat_id = await make_room(signed_in_client, "general")
    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    await next_event(bob_socket)

    response = await signed_in_client.delete(member_url(chat_id, bob.id, "removed"))

    assert response.status_code == 204
    assert await next_event(bob_socket) == {
        "type": "membership.revoked",
        "membership": {"chat_id": chat_id, "cause": "removed"},
    }
    assert await room_ban_repository.get(db, (chat_id, bob.id)) is not None
    await bob_socket.disconnect()


@pytest.mark.parametrize("cause", ["left", "deleted", "other"])
async def test_a_cause_outside_removed_and_banned_answers_422_and_changes_nothing(
    db, bob, signed_in_client, bob_client, cause
):
    chat_id = await make_room(signed_in_client, "general")
    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    response = await signed_in_client.delete(member_url(chat_id, bob.id, cause))

    assert response.status_code == 422
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is not None
    assert await room_ban_repository.get(db, (chat_id, bob.id)) is None


async def test_the_cause_is_required(bob, signed_in_client, bob_client):
    chat_id = await make_room(signed_in_client, "general")

    response = await signed_in_client.delete(f"{ROOMS_URL}{chat_id}/members/{bob.id}")

    assert response.status_code == 422


async def test_removal_without_a_cookie_answers_401(client):
    response = await client.delete(member_url(1, 2, "banned"))

    assert response.status_code == 401
