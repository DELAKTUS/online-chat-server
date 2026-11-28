import asyncio
import json

import pytest

from app.core.config import settings
from app.realtime.hub import hub
from app.realtime.presence import presence
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.schemas.presence import PresenceStatus


async def room_with(db, *members) -> int:
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    for member in members:
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": "member"}
        )
    await db.commit()
    return chat_id


async def open_socket(ws_connect, client):
    socket = await ws_connect(client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"
    return socket


async def send_activity(socket, idle_ms: int = 0) -> None:
    await socket.send_text(json.dumps({"type": "activity", "activity": {"idle_ms": idle_ms}}))


async def send_typing(socket, chat_id) -> None:
    await socket.send_text(json.dumps({"type": "typing", "typing": {"chat_id": chat_id}}))


async def frame(socket) -> dict:
    return json.loads((await socket.recv())["text"])


def changed(user, status: str) -> dict:
    return {"type": "presence.changed", "presence": {"user_id": user.id, "status": status}}


def queued(user) -> int:
    return sum(connection.queue.qsize() for connection in hub.topics[f"user:{user.id}"])


async def test_activity_reaches_the_co_member_and_every_tab_of_the_sender_once(
    db, user, bob, bob_client, signed_in_client, other_client, ws_connect
):
    chat_id = await room_with(db, user, bob)
    alice_tab_1 = await open_socket(ws_connect, signed_in_client)
    alice_tab_2 = await open_socket(ws_connect, other_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_activity(alice_tab_1)

    for socket in (bob_socket, alice_tab_1, alice_tab_2):
        assert await frame(socket) == changed(user, "online")
    await send_activity(alice_tab_1)
    await send_typing(alice_tab_1, chat_id)
    assert (await frame(bob_socket))["type"] == "typing.started"
    for socket in (alice_tab_1, alice_tab_2, bob_socket):
        await socket.disconnect()


async def test_users_sharing_two_chats_get_one_frame(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    chat_x = await room_with(db, user, bob)
    await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_activity(alice_socket)
    assert await frame(bob_socket) == changed(user, "online")
    await send_typing(alice_socket, chat_x)

    assert (await frame(bob_socket))["type"] == "typing.started"
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_a_user_sharing_no_chat_receives_nothing(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    await room_with(db, user)
    await room_with(db, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_activity(alice_socket)

    assert await frame(alice_socket) == changed(user, "online")
    assert queued(bob) == 0
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_the_last_tab_closing_publishes_offline_after_the_grace(
    db, user, bob, bob_client, signed_in_client, ws_connect, monkeypatch
):
    monkeypatch.setattr(settings, "PRESENCE_OFFLINE_GRACE_SECONDS", 0.05)
    await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    await send_activity(alice_socket)
    assert await frame(bob_socket) == changed(user, "online")

    await alice_socket.disconnect()

    assert await frame(bob_socket) == changed(user, "offline")
    assert user.id not in presence.published
    await bob_socket.disconnect()


async def test_a_reload_inside_the_grace_publishes_nothing(
    db, user, bob, bob_client, signed_in_client, ws_connect, monkeypatch
):
    monkeypatch.setattr(settings, "PRESENCE_OFFLINE_GRACE_SECONDS", 0.3)
    await room_with(db, user, bob)
    old_tab = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    await send_activity(old_tab)
    assert await frame(bob_socket) == changed(user, "online")

    await old_tab.disconnect()
    new_tab = await open_socket(ws_connect, signed_in_client)
    await send_activity(new_tab)
    await asyncio.sleep(0.5)

    assert queued(bob) == 0
    assert presence.published[user.id] is PresenceStatus.online
    await new_tab.disconnect()
    await bob_socket.disconnect()


async def test_a_socket_that_never_reported_activity_publishes_nothing_when_it_closes(
    db, user, bob, bob_client, signed_in_client, ws_connect, monkeypatch
):
    monkeypatch.setattr(settings, "PRESENCE_OFFLINE_GRACE_SECONDS", 0.05)
    await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await alice_socket.disconnect()
    await asyncio.sleep(0.2)

    assert queued(bob) == 0
    assert presence.published == {}
    await bob_socket.disconnect()


@pytest.mark.parametrize(
    "malformed",
    [
        {"type": "activity"},
        {"type": "activity", "activity": {}},
        {"type": "activity", "activity": {"idle_ms": "x"}},
    ],
)
async def test_malformed_activity_frames_are_ignored_and_the_socket_stays_open(
    malformed, db, user, signed_in_client, ws_connect
):
    await room_with(db, user)
    alice_socket = await open_socket(ws_connect, signed_in_client)

    await alice_socket.send_text(json.dumps(malformed))
    await send_activity(alice_socket)

    assert await frame(alice_socket) == changed(user, "online")
    await alice_socket.disconnect()
