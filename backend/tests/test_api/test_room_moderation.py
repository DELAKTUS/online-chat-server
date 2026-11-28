import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.security import password_hash
from app.main import app
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.user import user_repository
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


OWNER_TEXT = "The owner cannot leave the room"
ADMIN_TEXT = "Only the owner can ban an admin"
NOT_ADMIN_TEXT = "Only room admins can do this"


@pytest_asyncio.fixture(loop_scope="session")
async def dave(db):
    created = await user_repository.create(
        db,
        obj_in={
            "email": "dave@example.com",
            "username": "dave",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    return created


@pytest_asyncio.fixture(loop_scope="session")
async def dave_client(db, dave):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post(
            "/api/v1/auth/login",
            json={"email": dave.email, "password": "correct-horse-battery"},
        )
        assert response.status_code == 200
        yield http


async def join_as(db, client, chat_id: int, user_id: int, role: str = "member") -> None:
    assert (await client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    if role != "member":
        membership = await chat_member_repository.get(db, (chat_id, user_id))
        await chat_member_repository.update(db, db_obj=membership, obj_in={"role": role})
        await db.commit()


async def test_the_owner_bans_an_admin_and_the_admin_returns_as_a_member_after_an_unban(
    db, user, dave, signed_in_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")

    response = await signed_in_client.delete(member_url(chat_id, dave.id, "banned"))

    assert response.status_code == 204
    assert await chat_member_repository.get(db, (chat_id, dave.id)) is None
    assert await room_ban_repository.get(db, (chat_id, dave.id)) is not None
    await room_ban_repository.remove(db, id=(chat_id, dave.id))
    await db.commit()
    assert (await dave_client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    assert (await chat_member_repository.get(db, (chat_id, dave.id))).role == "member"


async def test_a_non_owner_admin_removes_plain_members(
    db, bob, carol, dave, signed_in_client, bob_client, carol_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")
    await join_as(db, bob_client, chat_id, bob.id)
    await join_as(db, carol_client, chat_id, carol.id)

    banned = await dave_client.delete(member_url(chat_id, bob.id, "banned"))
    removed = await dave_client.delete(member_url(chat_id, carol.id, "removed"))

    assert (banned.status_code, removed.status_code) == (204, 204)
    assert await chat_member_repository.get(db, (chat_id, bob.id)) is None
    assert await chat_member_repository.get(db, (chat_id, carol.id)) is None


async def test_a_non_owner_admin_cannot_target_an_admin_the_owner_or_themself(
    db, user, carol, dave, signed_in_client, carol_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")
    await join_as(db, carol_client, chat_id, carol.id, "admin")

    for target_id in (carol.id, user.id, dave.id):
        response = await dave_client.delete(member_url(chat_id, target_id, "banned"))

        assert response.status_code == 403
        assert response.json()["detail"] == ADMIN_TEXT
    assert await chat_member_repository.get(db, (chat_id, carol.id)) is not None
    assert await chat_member_repository.get(db, (chat_id, user.id)) is not None
    assert await chat_member_repository.get(db, (chat_id, dave.id)) is not None


@pytest.mark.parametrize("cause", ["banned", "removed"])
async def test_the_owner_cannot_remove_or_ban_themself_even_when_alone(
    db, user, signed_in_client, cause
):
    chat_id = await make_room(signed_in_client, "general")

    response = await signed_in_client.delete(member_url(chat_id, user.id, cause))

    assert response.status_code == 403
    assert response.json()["detail"] == OWNER_TEXT
    assert await chat_member_repository.get(db, (chat_id, user.id)) is not None
    assert await room_ban_repository.get(db, (chat_id, user.id)) is None


async def test_only_admins_of_that_room_may_remove_before_any_target_lookup(
    db, bob, carol, dave, signed_in_client, bob_client, carol_client, dave_client
):
    chat_id = await make_room(signed_in_client, "general")
    other_id = await make_room(dave_client, "elsewhere")
    await join_as(db, bob_client, chat_id, bob.id)
    await join_as(db, carol_client, chat_id, carol.id)

    for client in (bob_client, dave_client):
        for target_id in (carol.id, 999999):
            response = await client.delete(member_url(chat_id, target_id, "banned"))

            assert response.status_code == 403
            assert response.json()["detail"] == NOT_ADMIN_TEXT
    assert await chat_member_repository.get(db, (chat_id, carol.id)) is not None
    assert await chat_member_repository.get(db, (other_id, dave.id)) is not None


async def test_an_unknown_user_and_a_non_member_answer_404_with_their_texts(
    db, bob, signed_in_client
):
    chat_id = await make_room(signed_in_client, "general")

    unknown = await signed_in_client.delete(member_url(chat_id, 999999, "banned"))
    stranger = await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))

    assert unknown.status_code == 404
    assert unknown.json()["detail"] == "User not found"
    assert stranger.status_code == 404
    assert stranger.json()["detail"] == "bob is not a member of this room"
    assert await room_ban_repository.get(db, (chat_id, bob.id)) is None


async def test_a_second_removal_answers_404_and_keeps_the_first_ban(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)
    assert (await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))).status_code == 204

    again = await signed_in_client.delete(member_url(chat_id, bob.id, "removed"))

    assert again.status_code == 404
    assert again.json()["detail"] == "bob is not a member of this room"
    assert (await room_ban_repository.get(db, (chat_id, bob.id))).banned_by == user.id


async def test_a_missing_room_and_a_dialog_answer_404(db, bob, signed_in_client):
    dialog = await chat_repository.create(db, obj_in={"kind": "dm"})
    dialog_id = dialog.id
    await db.commit()

    for chat_id in (999999, dialog_id):
        response = await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))

        assert response.status_code == 404
        assert response.json()["detail"] == "Room not found"


async def test_removal_leaves_the_same_user_in_other_rooms_and_other_members_in_the_room(
    db, bob, carol, signed_in_client, bob_client, carol_client
):
    room_a = await make_room(signed_in_client, "alpha")
    room_b = await make_room(signed_in_client, "beta")
    for chat_id in (room_a, room_b):
        await join_as(db, bob_client, chat_id, bob.id)
    await join_as(db, carol_client, room_a, carol.id)

    response = await signed_in_client.delete(member_url(room_a, bob.id, "removed"))

    assert response.status_code == 204
    assert await chat_member_repository.get(db, (room_a, bob.id)) is None
    assert await chat_member_repository.get(db, (room_b, bob.id)) is not None
    assert await chat_member_repository.get(db, (room_a, carol.id)) is not None


async def test_removing_the_last_non_owner_member_leaves_the_owner_alone(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)

    await signed_in_client.delete(member_url(chat_id, bob.id, "removed"))

    members = (await signed_in_client.get(f"/api/v1/chats/{chat_id}/members")).json()
    assert [member["user_id"] for member in members] == [user.id]


async def test_leaving_locks_the_room_row_first(db, bob, signed_in_client, bob_client, monkeypatch):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)
    locked: list[int] = []
    get_for_update = room_repository.get_for_update

    async def spy(db, *, chat_id: int):
        locked.append(chat_id)
        return await get_for_update(db, chat_id=chat_id)

    monkeypatch.setattr(room_repository, "get_for_update", spy)

    response = await bob_client.post(f"{ROOMS_URL}{chat_id}/leave")

    assert response.status_code == 204
    assert locked == [chat_id]
