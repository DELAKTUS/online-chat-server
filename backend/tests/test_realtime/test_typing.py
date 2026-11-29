import asyncio
import json

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app import policy
from app.core.config import settings
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from tests.test_api.test_dialogs import unfriend
from tests.test_api.test_friend_requests import befriend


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


async def send_typing(socket, chat_id) -> None:
    await socket.send_text(json.dumps({"type": "typing", "typing": {"chat_id": chat_id}}))


def started(chat_id: int, user) -> dict:
    return {
        "type": "typing.started",
        "typing": {"chat_id": chat_id, "user_id": user.id, "username": user.username},
    }


async def test_typing_reaches_the_other_members_and_never_the_senders_tabs(
    db, user, bob, bob_client, signed_in_client, other_client, ws_connect
):
    chat_id = await room_with(db, user, bob)
    alice_tab_1 = await open_socket(ws_connect, signed_in_client)
    alice_tab_2 = await open_socket(ws_connect, other_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_typing(alice_tab_1, chat_id)

    assert json.loads((await bob_socket.recv())["text"]) == started(chat_id, user)
    for connection in hub.topics[f"user:{user.id}"]:
        connection.queue.put_nowait('{"probe": 1}')
    assert (await alice_tab_1.recv())["text"] == '{"probe": 1}'
    assert (await alice_tab_2.recv())["text"] == '{"probe": 1}'
    for socket in (alice_tab_1, alice_tab_2, bob_socket):
        await socket.disconnect()


async def test_second_frame_inside_the_interval_is_dropped_and_one_after_it_is_relayed(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    chat_x = await room_with(db, user, bob)
    chat_y = await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_typing(alice_socket, chat_x)
    await send_typing(alice_socket, chat_x)
    await send_typing(alice_socket, chat_y)

    assert json.loads((await bob_socket.recv())["text"]) == started(chat_x, user)
    assert json.loads((await bob_socket.recv())["text"]) == started(chat_y, user)

    hub.typing_relayed[(user.id, chat_x)] -= settings.TYPING_RELAY_INTERVAL_SECONDS + 1
    await send_typing(alice_socket, chat_x)

    assert json.loads((await bob_socket.recv())["text"]) == started(chat_x, user)
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_typing_for_a_chat_the_sender_is_not_in_is_dropped(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    foreign = await room_with(db, user)
    shared = await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_typing(bob_socket, foreign)
    await send_typing(bob_socket, shared)

    assert json.loads((await alice_socket.recv())["text"]) == started(shared, bob)
    assert (bob.id, foreign) not in hub.typing_relayed
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_typing_is_dropped_when_the_sender_is_subscribed_but_cannot_post(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    foreign = await room_with(db, user)
    shared = await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    hub.subscribe_user(bob.id, f"chat:{foreign}")

    await send_typing(bob_socket, foreign)
    await send_typing(bob_socket, shared)

    assert json.loads((await alice_socket.recv())["text"]) == started(shared, bob)
    await alice_socket.disconnect()
    await bob_socket.disconnect()


@pytest.mark.parametrize(
    "frame",
    [
        {"type": "typing"},
        {"type": "unknown"},
        {"type": "typing", "typing": {"chat_id": "x"}},
        {"type": "typing", "typing": {"chat_id": 0}},
        {"type": "typing", "typing": {"chat_id": 2147483648}},
        {"type": "typing", "typing": {}},
    ],
)
async def test_malformed_frames_are_ignored_and_the_socket_stays_open(
    frame, db, user, bob, bob_client, signed_in_client, ws_connect
):
    chat_id = await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await alice_socket.send_text(json.dumps(frame))
    await alice_socket.send_text("not json")
    await alice_socket.inbox.put({"type": "websocket.receive", "bytes": b"\x00\x01"})
    await send_typing(alice_socket, chat_id)

    assert json.loads((await bob_socket.recv())["text"]) == started(chat_id, user)
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_typing_database_failure_keeps_the_socket_open(
    db, user, bob, bob_client, signed_in_client, ws_connect, monkeypatch, caplog
):
    chat_id = await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    can_post = policy.can_post
    failed = asyncio.Event()

    async def flaky_can_post(*args, **kwargs):
        if not failed.is_set():
            failed.set()
            raise SQLAlchemyError("temporary failure")
        return await can_post(*args, **kwargs)

    monkeypatch.setattr(policy, "can_post", flaky_can_post)
    await send_typing(alice_socket, chat_id)
    await asyncio.wait_for(failed.wait(), 1)
    hub.typing_relayed[(user.id, chat_id)] -= settings.TYPING_RELAY_INTERVAL_SECONDS + 1
    await send_typing(alice_socket, chat_id)

    assert json.loads((await bob_socket.recv())["text"]) == started(chat_id, user)
    assert "Typing eligibility check failed" in caplog.text
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_typing_in_a_friends_dialog_reaches_the_partner(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_typing(bob_socket, chat_id)

    assert json.loads((await alice_socket.recv())["text"]) == started(chat_id, bob)
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_typing_in_a_read_only_dialog_is_dropped_and_the_socket_stays_open(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    await unfriend(db, user, bob)

    await send_typing(bob_socket, chat_id)

    for socket, member in ((alice_socket, user), (bob_socket, bob)):
        for connection in hub.topics[f"user:{member.id}"]:
            connection.queue.put_nowait('{"probe": 1}')
        assert (await socket.recv())["text"] == '{"probe": 1}'
    await alice_socket.disconnect()
    await bob_socket.disconnect()
