import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.security import password_hash
from app.main import app
from app.repositories.user import user_repository
from tests.test_api.test_friend_requests import befriend, send_request
from tests.test_api.test_room_invitations import assert_nothing_pending
from tests.test_api.test_room_membership import ROOMS_URL, make_room, next_event, open_socket
from tests.test_api.test_users import delete_account

PASSWORD = "correct-horse-battery"


@pytest_asyncio.fixture(loop_scope="session")
async def signed_in_user(db):
    clients: list[AsyncClient] = []

    async def create(username: str):
        created = await user_repository.create(
            db,
            obj_in={
                "email": f"{username}@example.com",
                "username": username,
                "password_hash": password_hash.hash(PASSWORD),
            },
        )
        await db.commit()
        http = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(http)
        response = await http.post(
            "/api/v1/auth/login", json={"email": created.email, "password": PASSWORD}
        )
        assert response.status_code == 200
        return created, http

    yield create
    for http in clients:
        await http.aclose()


def member_left(chat_id: int, user_id: int) -> dict:
    return {"type": "member.left", "member": {"chat_id": chat_id, "user_id": user_id}}


def user_deleted(user_id: int) -> dict:
    return {"type": "user.deleted", "user": {"id": user_id}}


async def join(client, chat_id: int) -> None:
    assert (await client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201


async def test_everyone_who_could_see_alice_hears_she_left_and_is_deleted(
    db,
    user,
    bob,
    carol,
    dave,
    signed_in_client,
    bob_client,
    carol_client,
    dave_client,
    signed_in_user,
    ws_connect,
):
    erin, erin_client = await signed_in_user("erin")
    frank, frank_client = await signed_in_user("frank")
    c_room = await make_room(carol_client, "c-room")
    await join(signed_in_client, c_room)
    await join(bob_client, c_room)
    dialog = await befriend(db, signed_in_client, bob_client, user, bob)
    await send_request(signed_in_client, "erin")
    a_room = await make_room(signed_in_client, "a-room")
    await join(frank_client, a_room)
    sockets = {
        person.id: await open_socket(ws_connect, http)
        for person, http in (
            (bob, bob_client),
            (carol, carol_client),
            (dave, dave_client),
            (erin, erin_client),
            (frank, frank_client),
        )
    }

    assert (await delete_account(signed_in_client)).status_code == 204

    bob_events = [await next_event(sockets[bob.id]) for _ in range(2)]
    assert member_left(c_room, user.id) in bob_events
    assert member_left(dialog, user.id) in bob_events
    assert await next_event(sockets[bob.id]) == user_deleted(user.id)
    assert await next_event(sockets[carol.id]) == member_left(c_room, user.id)
    assert await next_event(sockets[carol.id]) == user_deleted(user.id)
    assert await next_event(sockets[erin.id]) == user_deleted(user.id)
    assert await next_event(sockets[frank.id]) == user_deleted(user.id)
    assert await next_event(sockets[frank.id]) == {
        "type": "membership.revoked",
        "membership": {"chat_id": a_room, "cause": "deleted"},
    }
    for person in (bob, carol, dave, erin, frank):
        await assert_nothing_pending(sockets[person.id], person.id)
    for socket in sockets.values():
        await socket.disconnect()
