from datetime import UTC, datetime

from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.user import user_repository
from app.schemas.events import MemberLeft, MemberRef
from tests.test_api.test_room_membership import ROOMS_URL, make_room, next_event, open_socket
from tests.test_api.test_room_moderation import NOT_ADMIN_TEXT, join_as, member_url


def bans_url(chat_id: int, query: str = "") -> str:
    return f"{ROOMS_URL}{chat_id}/bans{query}"


def at(hour: int) -> datetime:
    return datetime(2026, 1, 1, hour, tzinfo=UTC)


async def ban_at(db, chat_id: int, user_id: int, banned_by: int | None, created_at: datetime):
    await room_ban_repository.create(
        db,
        obj_in={
            "chat_id": chat_id,
            "user_id": user_id,
            "banned_by": banned_by,
            "created_at": created_at,
        },
    )
    await db.commit()


async def test_the_list_shows_user_banner_and_time_for_a_ban_and_a_removal(
    db, user, bob, carol, signed_in_client, bob_client, carol_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)
    await join_as(db, carol_client, chat_id, carol.id)
    await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))
    await signed_in_client.delete(member_url(chat_id, carol.id, "removed"))

    response = await signed_in_client.get(bans_url(chat_id))

    assert response.status_code == 200
    body = response.json()
    assert (body["total"], body["pages"], body["page"], body["size"]) == (2, 1, 1, 2)
    alice = {"id": user.id, "username": "alice"}
    assert [item["user"] for item in body["items"]] == [
        {"id": bob.id, "username": "bob"},
        {"id": carol.id, "username": "carol"},
    ]
    for item in body["items"]:
        assert item["chat_id"] == chat_id
        assert item["user_id"] == item["user"]["id"]
        assert item["banned_by"] == user.id
        assert item["banned_by_user"] == alice
        assert item["created_at"]


async def test_bans_list_oldest_first_and_paginate(db, user, bob, carol, dave, signed_in_client):
    chat_id = await make_room(signed_in_client, "general")
    await ban_at(db, chat_id, bob.id, user.id, at(10))
    await ban_at(db, chat_id, carol.id, user.id, at(9))
    await ban_at(db, chat_id, dave.id, user.id, at(11))

    everything = await signed_in_client.get(bans_url(chat_id))
    page = await signed_in_client.get(bans_url(chat_id, "?skip=1&limit=1"))

    assert [item["user_id"] for item in everything.json()["items"]] == [carol.id, bob.id, dave.id]
    body = page.json()
    assert [item["user_id"] for item in body["items"]] == [bob.id]
    assert (body["total"], body["page"], body["size"], body["pages"]) == (3, 2, 1, 3)


async def test_bans_with_the_same_time_list_in_user_id_order(
    db, user, bob, carol, signed_in_client
):
    chat_id = await make_room(signed_in_client, "general")
    await ban_at(db, chat_id, carol.id, user.id, at(9))
    await ban_at(db, chat_id, bob.id, user.id, at(9))

    response = await signed_in_client.get(bans_url(chat_id))

    assert [item["user_id"] for item in response.json()["items"]] == [bob.id, carol.id]


async def test_a_ban_whose_banner_was_deleted_has_a_null_banner(
    db, user, bob, dave, signed_in_client
):
    chat_id = await make_room(signed_in_client, "general")
    await ban_at(db, chat_id, bob.id, dave.id, at(9))
    await user_repository.remove(db, id=dave.id)
    await db.commit()
    db.expire_all()

    response = await signed_in_client.get(bans_url(chat_id))

    item = response.json()["items"][0]
    assert item["banned_by"] is None
    assert item["banned_by_user"] is None
    assert item["user"] == {"id": bob.id, "username": "bob"}


async def test_a_room_without_bans_lists_an_empty_page(signed_in_client):
    chat_id = await make_room(signed_in_client, "general")

    response = await signed_in_client.get(bans_url(chat_id))

    assert response.status_code == 200
    body = response.json()
    assert (body["items"], body["total"], body["pages"], body["page"], body["size"]) == (
        [],
        0,
        1,
        1,
        0,
    )


async def test_a_non_owner_admin_reads_the_list(db, bob, dave, signed_in_client, dave_client):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")
    await ban_at(db, chat_id, bob.id, dave.id, at(9))

    response = await dave_client.get(bans_url(chat_id))

    assert response.status_code == 200
    assert response.json()["total"] == 1


async def test_a_member_and_an_outsider_get_403(
    db, bob, carol, signed_in_client, bob_client, carol_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, chat_id, bob.id)

    for client in (bob_client, carol_client):
        response = await client.get(bans_url(chat_id))

        assert response.status_code == 403
        assert response.json()["detail"] == NOT_ADMIN_TEXT


async def test_an_unknown_room_and_a_dm_chat_answer_404(db, signed_in_client):
    dm = await chat_repository.create(db, obj_in={"kind": "dm"})
    await db.commit()

    for chat_id in (999999, dm.id):
        response = await signed_in_client.get(bans_url(chat_id))

        assert response.status_code == 404
        assert response.json()["detail"] == "Room not found"


async def test_a_limit_above_100_answers_422(signed_in_client):
    chat_id = await make_room(signed_in_client, "general")

    assert (await signed_in_client.get(bans_url(chat_id, "?limit=101"))).status_code == 422


def unban_url(chat_id: int, user_id: int) -> str:
    return f"{ROOMS_URL}{chat_id}/bans/{user_id}"


NOT_BANNED_TEXT = "This user is not banned from this room"


async def test_an_admin_unbans_at_once_with_no_frame_and_the_user_rejoins_a_public_room(
    db, user, bob, dave, signed_in_client, bob_client, dave_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, dave_client, chat_id, dave.id, "admin")
    await join_as(db, bob_client, chat_id, bob.id)
    await signed_in_client.delete(member_url(chat_id, bob.id, "banned"))
    alice_socket = await open_socket(ws_connect, signed_in_client)
    dave_socket = await open_socket(ws_connect, dave_client)

    response = await dave_client.delete(unban_url(chat_id, bob.id))

    assert response.status_code == 204
    assert await room_ban_repository.get(db, (chat_id, bob.id)) is None
    probe = MemberLeft(member=MemberRef(chat_id=0, user_id=0))
    hub.publish(f"user:{user.id}", probe)
    hub.publish(f"user:{dave.id}", probe)
    assert (await next_event(alice_socket))["type"] == "member.left"
    assert (await next_event(dave_socket))["type"] == "member.left"
    rejoin = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    assert rejoin.status_code == 201
    assert (await chat_member_repository.get(db, (chat_id, bob.id))).role == "member"
    await alice_socket.disconnect()
    await dave_socket.disconnect()


async def test_after_an_unban_a_private_room_still_needs_an_invitation(
    db, user, bob, dave, signed_in_client, bob_client, dave_client
):
    chat_id = await make_room(signed_in_client, "secret", "private")
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": dave.id, "role": "admin"}
    )
    await db.commit()
    await ban_at(db, chat_id, bob.id, user.id, at(9))

    response = await dave_client.delete(unban_url(chat_id, bob.id))

    assert response.status_code == 204
    rejoin = await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    assert rejoin.status_code == 403
    assert rejoin.json()["detail"] == "This room can be joined only by invitation"


async def test_an_unban_leaves_the_ban_in_another_room(db, user, bob, signed_in_client):
    room_a = await make_room(signed_in_client, "alpha")
    room_b = await make_room(signed_in_client, "beta")
    await ban_at(db, room_a, bob.id, user.id, at(9))
    await ban_at(db, room_b, bob.id, user.id, at(9))

    response = await signed_in_client.delete(unban_url(room_a, bob.id))

    assert response.status_code == 204
    assert await room_ban_repository.get(db, (room_a, bob.id)) is None
    assert await room_ban_repository.get(db, (room_b, bob.id)) is not None


async def test_unbanning_a_user_with_no_ban_and_unbanning_twice_answer_404(
    db, user, bob, carol, signed_in_client
):
    chat_id = await make_room(signed_in_client, "general")
    await ban_at(db, chat_id, bob.id, user.id, at(9))
    first = await signed_in_client.delete(unban_url(chat_id, bob.id))

    second = await signed_in_client.delete(unban_url(chat_id, bob.id))
    never_banned = await signed_in_client.delete(unban_url(chat_id, carol.id))

    assert first.status_code == 204
    for response in (second, never_banned):
        assert response.status_code == 404
        assert response.json()["detail"] == NOT_BANNED_TEXT


async def test_a_member_cannot_unban_and_an_unknown_room_answers_404(
    db, user, bob, carol, signed_in_client, bob_client, carol_client
):
    chat_id = await make_room(signed_in_client, "general")
    await join_as(db, carol_client, chat_id, carol.id)
    await ban_at(db, chat_id, bob.id, user.id, at(9))

    forbidden = await carol_client.delete(unban_url(chat_id, bob.id))
    missing = await signed_in_client.delete(unban_url(999999, bob.id))

    assert forbidden.status_code == 403
    assert forbidden.json()["detail"] == NOT_ADMIN_TEXT
    assert await room_ban_repository.get(db, (chat_id, bob.id)) is not None
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Room not found"


async def test_remaining_bans_keep_oldest_first_order_after_an_unban(
    db, user, bob, carol, dave, signed_in_client
):
    chat_id = await make_room(signed_in_client, "general")
    await ban_at(db, chat_id, bob.id, user.id, at(9))
    await ban_at(db, chat_id, carol.id, user.id, at(10))
    await ban_at(db, chat_id, dave.id, user.id, at(11))

    await signed_in_client.delete(unban_url(chat_id, carol.id))

    listed = await signed_in_client.get(bans_url(chat_id))
    assert [item["user_id"] for item in listed.json()["items"]] == [bob.id, dave.id]
