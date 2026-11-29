import asyncio
import json
import uuid

import pytest

from app.repositories.chat_member import chat_member_repository
from app.repositories.room_ban import room_ban_repository

ROOMS_URL = "/api/v1/rooms/"


async def make_room(client, name: str, visibility: str = "public") -> int:
    response = await client.post(ROOMS_URL, json={"name": name, "visibility": visibility})
    assert response.status_code == 201
    return response.json()["chat_id"]


async def open_socket(ws_connect, http):
    socket = await ws_connect(http.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"
    return socket


async def next_event(socket) -> dict:
    return json.loads((await socket.recv())["text"])


async def send_activity(socket, idle_ms: int = 0) -> None:
    await socket.send_text(json.dumps({"type": "activity", "activity": {"idle_ms": idle_ms}}))


async def send(client, chat_id: int, text: str) -> None:
    response = await client.post(
        f"/api/v1/chats/{chat_id}/messages",
        json={"text": text, "client_msg_id": str(uuid.uuid4())},
    )
    assert response.status_code == 201


async def test_join_answers_201_and_starts_bob_with_nothing_unread_and_live_messages(
    db, bob, signed_in_client, bob_client, ws_connect
):
    alice_socket = await open_socket(ws_connect, signed_in_client)
    chat_id = await make_room(signed_in_client, "general")
    await next_event(alice_socket)
    await send(signed_in_client, chat_id, "one")
    await send(signed_in_client, chat_id, "two")
    await next_event(alice_socket)
    await next_event(alice_socket)
    bob_socket = await open_socket(ws_connect, bob_client)

    response = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    assert response.status_code == 201
    assert response.json()["chat_id"] == chat_id
    assert response.json()["name"] == "general"
    assert response.json()["owner"]["username"] == "alice"
    membership = await chat_member_repository.get(db, (chat_id, bob.id))
    assert membership.role == "member"
    assert membership.last_read_seq == 2
    for socket in (alice_socket, bob_socket):
        joined = await next_event(socket)
        assert joined["type"] == "member.joined"
        assert joined["member"]["user_id"] == bob.id
        assert joined["member"]["username"] == "bob"
        assert joined["member"]["role"] == "member"
    await send(signed_in_client, chat_id, "three")
    assert (await next_event(bob_socket))["message"]["text"] == "three"
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_an_active_joiner_shows_online_to_the_room(
    db, bob, signed_in_client, bob_client, ws_connect
):
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    chat_id = await make_room(signed_in_client, "general")
    await next_event(alice_socket)
    await bob_socket.send_text(json.dumps({"type": "activity", "activity": {"idle_ms": 0}}))
    await asyncio.sleep(0.1)

    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    frames = [await next_event(alice_socket), await next_event(alice_socket)]
    assert {frame["type"] for frame in frames} == {"member.joined", "presence.changed"}
    presence_frame = next(frame for frame in frames if frame["type"] == "presence.changed")
    assert presence_frame["presence"] == {"user_id": bob.id, "status": "online"}
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_an_offline_joiner_adds_no_presence_frame(
    db, bob, signed_in_client, bob_client, ws_connect
):
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    chat_id = await make_room(signed_in_client, "general")
    await next_event(alice_socket)

    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    assert (await next_event(alice_socket))["type"] == "member.joined"
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(alice_socket.outbox.get(), 0.3)
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_joining_a_private_room_answers_403(db, bob, signed_in_client, bob_client):
    chat_id = await make_room(signed_in_client, "secret", "private")

    response = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    assert response.status_code == 403
    assert response.json()["detail"] == "This room can be joined only by invitation"
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None


async def test_joining_a_room_that_banned_the_caller_answers_403(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await make_room(signed_in_client, "general")
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "banned_by": user.id}
    )
    await db.commit()

    response = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    assert response.status_code == 403
    assert response.json()["detail"] == "You are banned from this room"
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None


async def test_joining_twice_answers_409(signed_in_client, bob_client):
    chat_id = await make_room(signed_in_client, "general")

    first = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    second = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"] == "You are already a member of this room"


async def test_joining_an_unknown_room_answers_404(bob_client):
    response = await bob_client.post(f"{ROOMS_URL}999999/join")

    assert response.status_code == 404
    assert response.json()["detail"] == "Room not found"


async def test_join_without_a_cookie_answers_401(client):
    response = await client.post(f"{ROOMS_URL}1/join")

    assert response.status_code == 401


async def test_leave_answers_204_cuts_bobs_sockets_and_tells_the_others(
    db, bob, signed_in_client, bob_client, ws_connect
):
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    chat_id = await make_room(signed_in_client, "general")
    await next_event(alice_socket)
    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    await next_event(alice_socket)
    await next_event(bob_socket)

    response = await bob_client.post(f"{ROOMS_URL}{chat_id}/leave")

    assert response.status_code == 204
    assert await next_event(bob_socket) == {
        "type": "membership.revoked",
        "membership": {"chat_id": chat_id, "cause": "left"},
    }
    assert await next_event(alice_socket) == {
        "type": "member.left",
        "member": {"chat_id": chat_id, "user_id": bob.id},
    }
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None
    await send(signed_in_client, chat_id, "after")
    assert (await next_event(alice_socket))["message"]["text"] == "after"
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(bob_socket.outbox.get(), 0.3)
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_the_owner_cannot_leave(db, user, signed_in_client):
    chat_id = await make_room(signed_in_client, "general")

    response = await signed_in_client.post(f"{ROOMS_URL}{chat_id}/leave")

    assert response.status_code == 403
    assert response.json()["detail"] == "The owner cannot leave the room"
    assert await chat_member_repository.get(db, (chat_id, user.id)) is not None


async def test_a_non_member_leaving_answers_404(signed_in_client, bob_client):
    chat_id = await make_room(signed_in_client, "general")

    response = await bob_client.post(f"{ROOMS_URL}{chat_id}/leave")

    assert response.status_code == 404
    assert response.json()["detail"] == "You are not a member of this room"


async def test_leaving_an_unknown_room_answers_404(bob_client):
    response = await bob_client.post(f"{ROOMS_URL}999999/leave")

    assert response.status_code == 404
    assert response.json()["detail"] == "Room not found"


async def test_leave_without_a_cookie_answers_401(client):
    response = await client.post(f"{ROOMS_URL}1/leave")

    assert response.status_code == 401


async def test_a_member_can_leave_a_private_room(db, bob, signed_in_client, bob_client):
    chat_id = await make_room(signed_in_client, "secret", "private")
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await db.commit()

    response = await bob_client.post(f"{ROOMS_URL}{chat_id}/leave")

    assert response.status_code == 204
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None
