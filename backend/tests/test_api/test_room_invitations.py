import json

import pytest
from sqlalchemy import func, select

from app.models.room_invitation import RoomInvitation
from app.realtime.hub import hub
from app.repositories.chat_member import chat_member_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.room_invitation import room_invitation_repository
from app.repositories.user_ban import user_ban_repository
from tests.test_api.test_room_membership import (
    ROOMS_URL,
    make_room,
    next_event,
    open_socket,
    send,
)

INVITATIONS_URL = "/api/v1/invitations/"


def invite_url(chat_id: int) -> str:
    return f"{ROOMS_URL}{chat_id}/invitations"


def accept_url(chat_id: int) -> str:
    return f"{INVITATIONS_URL}{chat_id}/accept"


def decline_url(chat_id: int) -> str:
    return f"{INVITATIONS_URL}{chat_id}"


async def add_member(db, chat_id: int, user_id: int) -> None:
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": user_id, "role": "member"}
    )
    await db.commit()


async def invitation_count(db) -> int:
    return await db.scalar(select(func.count()).select_from(RoomInvitation))


async def assert_nothing_pending(socket, user_id: int) -> None:
    for connection in hub.topics[f"user:{user_id}"]:
        connection.queue.put_nowait('{"probe": 1}')
    assert json.loads((await socket.recv())["text"]) == {"probe": 1}


async def test_a_member_invites_and_only_the_invitees_sockets_hear_about_it(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await add_member(db, chat_id, bob.id)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    carol_tab_1 = await open_socket(ws_connect, carol_client)
    carol_tab_2 = await open_socket(ws_connect, carol_client)

    response = await bob_client.post(invite_url(chat_id), json={"username": "carol"})

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "chat_id": chat_id,
        "room": {
            "chat_id": chat_id,
            "name": "core-team",
            "description": "",
            "visibility": "private",
            "owner_id": user.id,
            "owner": {"id": user.id, "username": "alice"},
        },
        "inviter_id": bob.id,
        "inviter": {"id": bob.id, "username": "bob"},
        "created_at": body["created_at"],
    }
    for socket in (carol_tab_1, carol_tab_2):
        assert await next_event(socket) == {"type": "invitation.created", "invitation": body}
    await assert_nothing_pending(alice_socket, user.id)
    await assert_nothing_pending(bob_socket, bob.id)
    for socket in (alice_socket, bob_socket, carol_tab_1, carol_tab_2):
        await socket.disconnect()


async def test_the_username_is_lowercased_before_the_lookup(db, carol, signed_in_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")

    response = await signed_in_client.post(invite_url(chat_id), json={"username": "Carol"})

    assert response.status_code == 201
    assert await invitation_count(db) == 1


async def test_a_malformed_username_answers_422(signed_in_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")

    response = await signed_in_client.post(invite_url(chat_id), json={"username": "ca rol"})

    assert response.status_code == 422


async def test_a_missing_room_answers_404(signed_in_client, carol):
    response = await signed_in_client.post(invite_url(999999), json={"username": "carol"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Room not found"


async def test_a_non_member_cannot_invite(db, carol, signed_in_client, dave_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")

    response = await dave_client.post(invite_url(chat_id), json={"username": "carol"})

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this room"
    assert await invitation_count(db) == 0


async def test_a_public_room_refuses_invitations(db, carol, signed_in_client):
    chat_id = await make_room(signed_in_client, "general", "public")

    response = await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})

    assert response.status_code == 403
    assert response.json()["detail"] == "Public rooms are joined from the catalog"
    assert await invitation_count(db) == 0


async def test_an_unknown_username_answers_404_naming_it(signed_in_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")

    response = await signed_in_client.post(invite_url(chat_id), json={"username": "nobody"})

    assert response.status_code == 404
    assert response.json()["detail"] == 'No user named "nobody"'


async def test_inviting_yourself_answers_409(db, signed_in_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")

    response = await signed_in_client.post(invite_url(chat_id), json={"username": "alice"})

    assert response.status_code == 409
    assert response.json()["detail"] == "You are already a member"
    assert await invitation_count(db) == 0


async def test_inviting_a_member_answers_409_naming_them(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await add_member(db, chat_id, bob.id)

    response = await bob_client.post(invite_url(chat_id), json={"username": "alice"})

    assert response.status_code == 409
    assert response.json()["detail"] == "alice is already a member"
    assert await invitation_count(db) == 0


async def test_inviting_a_banned_user_answers_403_naming_them(db, user, dave, signed_in_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": dave.id, "banned_by": user.id}
    )
    await db.commit()

    response = await signed_in_client.post(invite_url(chat_id), json={"username": "dave"})

    assert response.status_code == 403
    assert response.json()["detail"] == "dave is banned from this room"
    assert await invitation_count(db) == 0


async def test_a_second_pending_invitation_answers_409_and_leaves_one_row(
    db, carol, signed_in_client
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    first = await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})
    assert first.status_code == 201

    again = await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})

    assert again.status_code == 409
    assert again.json()["detail"] == "carol already has a pending invitation"
    assert await invitation_count(db) == 1


async def test_the_inbox_lists_only_the_callers_pending_invitations(
    db, carol, signed_in_client, carol_client, dave_client
):
    first = await make_room(signed_in_client, "core-team", "private")
    second = await make_room(signed_in_client, "back-room", "private")
    sent = []
    for chat_id in (first, second):
        response = await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})
        sent.append(response.json())

    inbox = await carol_client.get(INVITATIONS_URL)

    assert inbox.status_code == 200
    assert sorted(inbox.json(), key=lambda item: item["chat_id"]) == sorted(
        sent, key=lambda item: item["chat_id"]
    )
    assert (await dave_client.get(INVITATIONS_URL)).json() == []


async def test_accepting_joins_the_room_and_every_tab_of_the_invitee_drops_the_invitation(
    db, carol, signed_in_client, carol_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await send(signed_in_client, chat_id, "one")
    await send(signed_in_client, chat_id, "two")
    await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})
    alice_socket = await open_socket(ws_connect, signed_in_client)
    carol_tab_1 = await open_socket(ws_connect, carol_client)
    carol_tab_2 = await open_socket(ws_connect, carol_client)

    response = await carol_client.post(accept_url(chat_id))

    assert response.status_code == 201
    assert response.json()["chat_id"] == chat_id
    assert response.json()["name"] == "core-team"
    for socket in (carol_tab_1, carol_tab_2):
        joined = await next_event(socket)
        assert joined["type"] == "member.joined"
        assert joined["member"]["user_id"] == carol.id
        assert await next_event(socket) == {
            "type": "invitation.deleted",
            "invitation": {"chat_id": chat_id},
        }
    assert (await next_event(alice_socket))["type"] == "member.joined"
    membership = await chat_member_repository.get(db, (chat_id, carol.id))
    assert membership.role == "member"
    assert membership.last_read_seq == 2
    assert await invitation_count(db) == 0
    await send(signed_in_client, chat_id, "three")
    for socket in (carol_tab_1, carol_tab_2):
        assert (await next_event(socket))["message"]["text"] == "three"
    history = await carol_client.get(f"/api/v1/chats/{chat_id}/messages")
    assert history.status_code == 200
    assert {item["text"] for item in history.json()["items"]} == {"one", "two", "three"}
    for socket in (alice_socket, carol_tab_1, carol_tab_2):
        await socket.disconnect()


async def test_a_second_accept_answers_404(db, carol, signed_in_client, carol_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})
    assert (await carol_client.post(accept_url(chat_id))).status_code == 201

    again = await carol_client.post(accept_url(chat_id))

    assert again.status_code == 404
    assert again.json()["detail"] == "This invitation no longer exists"


async def test_accept_without_an_invitation_answers_404(db, carol, signed_in_client, bob_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})

    uninvited = await bob_client.post(accept_url(chat_id))
    missing_room = await bob_client.post(accept_url(999999))

    for response in (uninvited, missing_room):
        assert response.status_code == 404
        assert response.json()["detail"] == "This invitation no longer exists"
    assert await chat_member_repository.get(db, (chat_id, carol.id)) is None
    assert await invitation_count(db) == 1


async def test_a_banned_invitee_cannot_accept(db, user, dave, signed_in_client, dave_client):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": dave.id, "banned_by": user.id}
    )
    await room_invitation_repository.create(
        db, obj_in={"chat_id": chat_id, "invitee_id": dave.id, "inviter_id": user.id}
    )
    await db.commit()

    response = await dave_client.post(accept_url(chat_id))

    assert response.status_code == 403
    assert response.json()["detail"] == "You are banned from this room"
    assert await chat_member_repository.get(db, (chat_id, dave.id)) is None
    assert await invitation_count(db) == 1


async def test_a_failure_between_the_join_and_the_invitation_delete_leaves_neither(
    db, carol, signed_in_client, carol_client, monkeypatch
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})
    carol_id = carol.id

    async def failing_remove(*args, **kwargs):
        raise RuntimeError("delete failed")

    monkeypatch.setattr(room_invitation_repository, "remove", failing_remove)

    with pytest.raises(RuntimeError):
        await carol_client.post(accept_url(chat_id))
    await db.rollback()

    assert await chat_member_repository.get(db, (chat_id, carol_id)) is None
    assert await invitation_count(db) == 1


async def test_declining_tells_only_the_invitees_tabs_and_creates_no_membership(
    db, user, carol, signed_in_client, carol_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})
    alice_socket = await open_socket(ws_connect, signed_in_client)
    carol_tab_1 = await open_socket(ws_connect, carol_client)
    carol_tab_2 = await open_socket(ws_connect, carol_client)

    response = await carol_client.delete(decline_url(chat_id))

    assert response.status_code == 204
    for socket in (carol_tab_1, carol_tab_2):
        assert await next_event(socket) == {
            "type": "invitation.deleted",
            "invitation": {"chat_id": chat_id},
        }
    await assert_nothing_pending(alice_socket, user.id)
    assert await chat_member_repository.get(db, (chat_id, carol.id)) is None
    assert await invitation_count(db) == 0
    again = await carol_client.delete(decline_url(chat_id))
    assert again.status_code == 404
    assert again.json()["detail"] == "This invitation no longer exists"
    for socket in (alice_socket, carol_tab_1, carol_tab_2):
        await socket.disconnect()


async def user_ban(db, banner, banned) -> None:
    await user_ban_repository.create(db, obj_in={"banner_id": banner.id, "banned_id": banned.id})
    await db.commit()


async def test_a_banned_user_cannot_invite_the_banner(db, user, bob, signed_in_client, bob_client):
    chat_id = await make_room(bob_client, "bobs-room", "private")
    await user_ban(db, user, bob)

    response = await bob_client.post(invite_url(chat_id), json={"username": "alice"})

    assert response.status_code == 403
    assert response.json() == {"detail": "You cannot invite this user"}
    assert await invitation_count(db) == 0


async def test_the_banner_may_invite_the_banned_user_and_they_may_accept(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await user_ban(db, user, bob)

    invited = await signed_in_client.post(invite_url(chat_id), json={"username": "bob"})
    accepted = await bob_client.post(accept_url(chat_id))

    assert invited.status_code == 201
    assert accepted.status_code == 201
    assert await chat_member_repository.exists(db, chat_id=chat_id, user_id=bob.id)


async def test_the_banner_cannot_accept_an_invitation_from_the_banned_user(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await make_room(bob_client, "bobs-room", "private")
    invited = await bob_client.post(invite_url(chat_id), json={"username": "alice"})
    assert invited.status_code == 201
    await user_ban(db, user, bob)

    response = await signed_in_client.post(accept_url(chat_id))

    assert response.status_code == 403
    assert response.json() == {"detail": "You cannot accept this invitation"}
    assert not await chat_member_repository.exists(db, chat_id=chat_id, user_id=user.id)
    assert await invitation_count(db) == 1
