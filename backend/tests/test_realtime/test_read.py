import json

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.models.chat_member import ChatMember
from app.realtime.hub import hub
from app.schemas.message import MAX_SEQ
from app.services.chat import chat_service
from tests.test_realtime.test_typing import open_socket, room_with


async def send_read(socket, chat_id, seq) -> None:
    await socket.send_text(json.dumps({"type": "read", "read": {"chat_id": chat_id, "seq": seq}}))


def read_state(chat_id: int, last_read_seq: int, unread_count: int) -> dict:
    return {
        "type": "read_state.updated",
        "read_state": {
            "chat_id": chat_id,
            "last_read_seq": last_read_seq,
            "unread_count": unread_count,
        },
    }


async def cursor_of(db, chat_id: int, user_id: int) -> int | None:
    return await db.scalar(
        select(ChatMember.last_read_seq).where(
            ChatMember.chat_id == chat_id, ChatMember.user_id == user_id
        )
    )


async def assert_silent(socket, user_id: int) -> None:
    for connection in hub.topics[f"user:{user_id}"]:
        connection.queue.put_nowait('{"probe": 1}')
    assert (await socket.recv())["text"] == '{"probe": 1}'


async def test_read_moves_the_cursor_and_reaches_every_tab_of_the_reader_only(
    db, user, bob, bob_client, signed_in_client, other_client, ws_connect, add_message
):
    chat_id = await room_with(db, user, bob)
    for _ in range(3):
        await add_message(chat_id, bob.id)
    alice_tab_1 = await open_socket(ws_connect, signed_in_client)
    alice_tab_2 = await open_socket(ws_connect, other_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_read(alice_tab_1, chat_id, 2)

    for tab in (alice_tab_1, alice_tab_2):
        assert json.loads((await tab.recv())["text"]) == read_state(chat_id, 2, 1)
    assert await cursor_of(db, chat_id, user.id) == 2
    await assert_silent(bob_socket, bob.id)
    for socket in (alice_tab_1, alice_tab_2, bob_socket):
        await socket.disconnect()


async def test_read_stops_at_the_last_seq_and_an_older_read_does_nothing(
    db, user, signed_in_client, ws_connect, add_message
):
    chat_id = await room_with(db, user)
    other = await room_with(db, user)
    for _ in range(3):
        await add_message(chat_id, None)
    await add_message(other, None)
    socket = await open_socket(ws_connect, signed_in_client)

    await send_read(socket, chat_id, 99999)
    assert json.loads((await socket.recv())["text"]) == read_state(chat_id, 3, 0)
    await send_read(socket, chat_id, 1)
    await send_read(socket, other, 1)

    assert json.loads((await socket.recv())["text"]) == read_state(other, 1, 0)
    assert await cursor_of(db, chat_id, user.id) == 3
    await socket.disconnect()


async def test_read_for_a_chat_the_sender_is_not_in_is_ignored(
    db, user, bob, bob_client, signed_in_client, ws_connect, add_message
):
    foreign = await room_with(db, user)
    shared = await room_with(db, user, bob)
    await add_message(foreign, None)
    await add_message(shared, user.id)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_read(bob_socket, foreign, 1)
    hub.subscribe_user(bob.id, f"chat:{foreign}")
    await send_read(bob_socket, foreign, 1)
    await send_read(bob_socket, shared, 1)

    assert json.loads((await bob_socket.recv())["text"]) == read_state(shared, 1, 0)
    assert await cursor_of(db, foreign, bob.id) is None
    assert await db.scalar(select(func.count()).select_from(ChatMember)) == 3
    await bob_socket.disconnect()


@pytest.mark.parametrize(
    "frame",
    [
        {"type": "read"},
        {"type": "read", "read": {"chat_id": 1}},
        {"type": "read", "read": {"seq": 1}},
        {"type": "read", "read": {"chat_id": 0, "seq": 1}},
        {"type": "read", "read": {"chat_id": 1, "seq": 0}},
        {"type": "read", "read": {"chat_id": 1, "seq": "x"}},
        {"type": "read", "read": {"chat_id": 1, "seq": MAX_SEQ + 1}},
    ],
)
async def test_malformed_read_frames_are_ignored_and_the_socket_stays_open(
    frame, db, user, signed_in_client, ws_connect, add_message
):
    chat_id = await room_with(db, user)
    await add_message(chat_id, None)
    socket = await open_socket(ws_connect, signed_in_client)

    await socket.send_text(json.dumps(frame))
    await send_read(socket, chat_id, 1)

    assert json.loads((await socket.recv())["text"]) == read_state(chat_id, 1, 0)
    await socket.disconnect()


async def test_read_retries_a_transient_database_failure(
    db, user, signed_in_client, ws_connect, add_message, monkeypatch
):
    chat_id = await room_with(db, user)
    await add_message(chat_id, None)
    socket = await open_socket(ws_connect, signed_in_client)
    mark_read = chat_service.mark_read
    calls = 0

    async def flaky_mark_read(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise SQLAlchemyError("temporary failure")
        await mark_read(*args, **kwargs)

    monkeypatch.setattr(chat_service, "mark_read", flaky_mark_read)
    await send_read(socket, chat_id, 1)

    assert json.loads((await socket.recv())["text"]) == read_state(chat_id, 1, 0)
    assert calls == 2
    await socket.disconnect()


async def test_read_closes_after_a_persistent_database_failure(
    db, user, signed_in_client, ws_connect, add_message, monkeypatch, caplog
):
    chat_id = await room_with(db, user)
    await add_message(chat_id, None)
    socket = await open_socket(ws_connect, signed_in_client)
    calls = 0

    async def broken_mark_read(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise SQLAlchemyError("persistent failure")

    monkeypatch.setattr(chat_service, "mark_read", broken_mark_read)
    await send_read(socket, chat_id, 1)

    assert (await socket.recv()) == {"type": "websocket.close", "code": 1011, "reason": ""}
    assert calls == 2
    assert "Read cursor update failed; closing socket" in caplog.text
    await socket.task
