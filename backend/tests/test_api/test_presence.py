import asyncio
import json

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.security import password_hash
from app.main import app
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.user import user_repository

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


async def send_activity(socket, idle_ms: int = 0) -> None:
    await socket.send_text(json.dumps({"type": "activity", "activity": {"idle_ms": idle_ms}}))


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
