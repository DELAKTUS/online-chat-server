import asyncio
import json
import logging

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.security import password_hash
from app.main import app
from app.realtime.hub import hub
from app.realtime.presence import presence
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.friendship import friendship_repository
from app.repositories.user import user_repository
from app.services.friend_request import friend_request_service
from app.services.friendship import announce_friendship_ended
from tests.test_api.test_friend_requests import accept_url, befriend, send_request
from tests.test_api.test_friends import FRIENDS_URL
from tests.test_api.test_room_membership import send_activity
from tests.test_api.test_user_bans import BANS_URL

PRESENCE_URL = "/api/v1/presence/"


@pytest_asyncio.fixture(loop_scope="session")
async def carol(db):
    created = await user_repository.create(
        db,
        obj_in={
            "email": "carol@example.com",
            "username": "carol",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    return created


@pytest_asyncio.fixture(loop_scope="session")
async def carol_client(db, carol):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post(
            "/api/v1/auth/login",
            json={"email": carol.email, "password": "correct-horse-battery"},
        )
        assert response.status_code == 200
        yield http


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


async def frame(socket) -> dict:
    return json.loads((await socket.recv())["text"])


async def snapshot(client) -> list[dict]:
    response = await client.get(PRESENCE_URL)
    assert response.status_code == 200
    return response.json()


async def test_snapshot_lists_co_members_and_the_caller_with_their_status(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_activity(bob_socket)
    assert (await frame(alice_socket))["presence"]["user_id"] == bob.id
    await send_activity(alice_socket)
    assert (await frame(alice_socket))["presence"]["user_id"] == user.id

    assert sorted(await snapshot(signed_in_client), key=lambda item: item["user_id"]) == [
        {"user_id": user.id, "status": "online"},
        {"user_id": bob.id, "status": "online"},
    ]
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_snapshot_lists_an_idle_co_member_as_afk(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    await send_activity(bob_socket, idle_ms=(settings.PRESENCE_IDLE_SECONDS + 1) * 1000)
    assert (await frame(alice_socket))["presence"]["status"] == "afk"

    assert await snapshot(signed_in_client) == [{"user_id": bob.id, "status": "afk"}]
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_snapshot_never_lists_a_user_who_shares_no_chat(
    db, user, bob, carol, bob_client, carol_client, signed_in_client, ws_connect
):
    await room_with(db, user, bob)
    carol_socket = await open_socket(ws_connect, carol_client)

    await send_activity(carol_socket)
    assert (await frame(carol_socket))["presence"]["user_id"] == carol.id

    assert await snapshot(signed_in_client) == []
    await carol_socket.disconnect()


async def test_snapshot_keeps_a_user_inside_the_offline_grace_and_drops_them_after(
    db, user, bob, bob_client, signed_in_client, ws_connect, monkeypatch
):
    monkeypatch.setattr(settings, "PRESENCE_OFFLINE_GRACE_SECONDS", 0.3)
    await room_with(db, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    await send_activity(bob_socket)
    assert (await frame(alice_socket))["presence"]["status"] == "online"

    await bob_socket.disconnect()

    assert await snapshot(signed_in_client) == [{"user_id": bob.id, "status": "online"}]
    await asyncio.sleep(0.4)
    assert await snapshot(signed_in_client) == []
    await alice_socket.disconnect()


async def test_snapshot_without_a_cookie_answers_401(client):
    response = await client.get(PRESENCE_URL)

    assert response.status_code == 401


ENDINGS = ["removal", "alice_ban", "bob_ban"]


async def end_friendship(how, alice_client, bob_client, bob) -> None:
    if how == "removal":
        response = await alice_client.delete(f"{FRIENDS_URL}{bob.id}")
    elif how == "alice_ban":
        response = await alice_client.post(BANS_URL, json={"username": "bob"})
    else:
        response = await bob_client.post(BANS_URL, json={"username": "alice"})
    assert response.status_code in (201, 204)


async def heard_presence(listener_socket, listener, mover_socket, mover) -> int:
    await send_activity(mover_socket)
    while True:
        event = await frame(mover_socket)
        if event["type"] == "presence.changed" and event["presence"]["user_id"] == mover.id:
            break
    for connection in hub.topics[f"user:{listener.id}"]:
        connection.queue.put_nowait('{"probe": 1}')
    heard = 0
    while (event := await frame(listener_socket)) != {"probe": 1}:
        heard += event["type"] == "presence.changed" and event["presence"]["user_id"] == mover.id
    return heard


async def test_friends_with_no_shared_room_hear_each_others_status(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    assert await heard_presence(alice_socket, user, bob_socket, bob) == 1
    assert await heard_presence(bob_socket, bob, alice_socket, user) == 1
    await alice_socket.disconnect()
    await bob_socket.disconnect()


@pytest.mark.parametrize("how", ENDINGS)
async def test_after_the_friendship_ends_no_status_change_crosses_the_dialog(
    db, user, bob, signed_in_client, bob_client, ws_connect, how
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    await end_friendship(how, signed_in_client, bob_client, bob)

    assert await heard_presence(alice_socket, user, bob_socket, bob) == 0
    assert await heard_presence(bob_socket, bob, alice_socket, user) == 0
    await alice_socket.disconnect()
    await bob_socket.disconnect()


@pytest.mark.parametrize("how", ENDINGS)
async def test_after_the_friendship_ends_a_shared_room_still_carries_presence_once(
    db, user, bob, signed_in_client, bob_client, ws_connect, how
):
    await room_with(db, user, bob)
    await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    await end_friendship(how, signed_in_client, bob_client, bob)

    assert await heard_presence(alice_socket, user, bob_socket, bob) == 1
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_friending_again_restores_presence_through_the_dialog(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    await end_friendship("removal", signed_in_client, bob_client, bob)
    request_id = await send_request(bob_client, "alice")
    assert (await signed_in_client.post(accept_url(request_id))).status_code == 204

    assert await heard_presence(alice_socket, user, bob_socket, bob) == 1
    await alice_socket.disconnect()
    await bob_socket.disconnect()


async def test_a_failing_publish_after_a_removal_still_hides_the_dialog_for_both(
    db, user, bob, signed_in_client, bob_client, monkeypatch, caplog
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    def broken(*args, **kwargs) -> None:
        raise RuntimeError("hub down")

    monkeypatch.setattr(hub, "publish", broken)

    with caplog.at_level(logging.WARNING):
        response = await signed_in_client.delete(f"{FRIENDS_URL}{bob.id}")

    assert response.status_code == 204
    assert "Post-commit step failed" in caplog.text
    assert f"chat:{chat_id}" in presence.hidden[user.id]
    assert f"chat:{chat_id}" in presence.hidden[bob.id]


async def test_each_handshake_recomputes_only_its_own_user_after_an_unseen_unfriend(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    assert await friendship_repository.delete_pair(db, user_a=user.id, user_b=bob.id)
    await db.commit()
    bob_socket = await open_socket(ws_connect, bob_client)

    assert await heard_presence(alice_socket, user, bob_socket, bob) == 0

    alice_again = await open_socket(ws_connect, signed_in_client)

    assert await heard_presence(bob_socket, bob, alice_again, user) == 0
    for socket in (alice_socket, alice_again, bob_socket):
        await socket.disconnect()


async def test_a_handshake_that_read_before_a_removal_cannot_undo_the_hide(db, user, bob):
    topic = "chat:7"
    async with hub.user_locks[user.id]:
        task = asyncio.create_task(announce_friendship_ended(7, user.id, bob.id))
        await asyncio.sleep(0)
        assert topic in presence.hidden[user.id]
        presence.hidden[user.id] = set()

    await task

    assert topic in presence.hidden[user.id]
    assert topic in presence.hidden[bob.id]


async def test_a_handshake_that_read_before_an_accept_cannot_undo_the_unhide(db, user, bob):
    work = await friend_request_service.accept_write_step(db, sender=user, recipient=bob)
    dialog = await dm_pair_repository.get(db, (min(user.id, bob.id), max(user.id, bob.id)))
    assert dialog is not None
    topic = f"chat:{dialog.chat_id}"
    presence.hidden[user.id] = {topic}
    presence.hidden[bob.id] = {topic}
    async with hub.user_locks[user.id]:
        task = asyncio.create_task(work())
        await asyncio.sleep(0)
        assert topic not in presence.hidden[user.id]
        presence.hidden[user.id] = {topic}

    await task

    assert topic not in presence.hidden[user.id]
    assert topic not in presence.hidden[bob.id]


async def test_snapshot_lists_a_friend_who_shares_no_room(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    bob_socket = await open_socket(ws_connect, bob_client)
    await send_activity(bob_socket)
    assert (await frame(bob_socket))["presence"]["user_id"] == bob.id

    assert await snapshot(signed_in_client) == [{"user_id": bob.id, "status": "online"}]
    await bob_socket.disconnect()


@pytest.mark.parametrize("shared_room", [False, True])
@pytest.mark.parametrize("how", ENDINGS)
async def test_snapshot_drops_a_former_friend_unless_they_share_a_room(
    db, user, bob, signed_in_client, bob_client, ws_connect, how, shared_room
):
    if shared_room:
        await room_with(db, user, bob)
    await befriend(db, signed_in_client, bob_client, user, bob)
    bob_socket = await open_socket(ws_connect, bob_client)
    await send_activity(bob_socket)
    assert (await frame(bob_socket))["presence"]["user_id"] == bob.id
    await end_friendship(how, signed_in_client, bob_client, bob)

    expected = [{"user_id": bob.id, "status": "online"}] if shared_room else []
    assert await snapshot(signed_in_client) == expected
    await bob_socket.disconnect()


async def test_snapshot_lists_a_friend_again_after_friending_again(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    bob_socket = await open_socket(ws_connect, bob_client)
    await send_activity(bob_socket)
    assert (await frame(bob_socket))["presence"]["user_id"] == bob.id
    await end_friendship("removal", signed_in_client, bob_client, bob)
    request_id = await send_request(bob_client, "alice")
    assert (await signed_in_client.post(accept_url(request_id))).status_code == 204

    assert await snapshot(signed_in_client) == [{"user_id": bob.id, "status": "online"}]
    await bob_socket.disconnect()
