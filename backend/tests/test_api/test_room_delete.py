import logging
import uuid

import pytest
from sqlalchemy import func, select

from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.message import Message
from app.models.room import Room
from app.models.room_ban import RoomBan
from app.models.room_invitation import RoomInvitation
from app.realtime.hub import hub
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.room_invitation import room_invitation_repository
from app.repositories.user import user_repository
from tests.test_api.test_room_membership import (
    ROOMS_URL,
    make_room,
    next_event,
    open_socket,
    send,
)

TABLES = (
    (Chat, Chat.id),
    (Room, Room.chat_id),
    (ChatMember, ChatMember.chat_id),
    (Message, Message.chat_id),
    (RoomBan, RoomBan.chat_id),
    (RoomInvitation, RoomInvitation.chat_id),
)


def room_url(chat_id: int) -> str:
    return f"{ROOMS_URL}{chat_id}"


async def row_counts(db, chat_id: int) -> dict[str, int]:
    return {
        model.__tablename__: await db.scalar(
            select(func.count()).select_from(model).where(column == chat_id)
        )
        for model, column in TABLES
    }


async def fill_room(db, user, name: str, client, *, members, admin, banned, invitee, messages=3):
    chat_id = await make_room(client, name)
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": admin.id, "role": "admin"}
    )
    for member in members:
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": "member"}
        )
    room = await room_repository.get(db, chat_id)
    await room_repository.update(db, db_obj=room, obj_in={"visibility": "private"})
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": banned.id, "banned_by": user.id}
    )
    await room_invitation_repository.create(
        db, obj_in={"chat_id": chat_id, "invitee_id": invitee.id, "inviter_id": user.id}
    )
    await db.commit()
    for number in range(messages):
        await send(client, chat_id, f"m{number}")
    return chat_id


@pytest.fixture
async def erin(db):
    created = await user_repository.create(
        db, obj_in={"email": "erin@example.com", "username": "erin", "password_hash": "x"}
    )
    await db.commit()
    return created


async def test_delete_removes_every_row_and_tells_members_and_invitees(
    db,
    user,
    bob,
    carol,
    dave,
    erin,
    signed_in_client,
    bob_client,
    carol_client,
    dave_client,
    ws_connect,
):
    chat_id = await fill_room(
        db,
        user,
        "general",
        signed_in_client,
        members=[carol],
        admin=bob,
        banned=erin,
        invitee=dave,
    )
    other_id = await fill_room(
        db,
        user,
        "other",
        signed_in_client,
        members=[carol],
        admin=bob,
        banned=erin,
        invitee=dave,
        messages=2,
    )
    other_before = await row_counts(db, other_id)
    assert other_before == {
        "chats": 1,
        "rooms": 1,
        "chat_members": 3,
        "messages": 2,
        "room_bans": 1,
        "room_invitations": 1,
    }
    sockets = {
        "alice": (user.id, await open_socket(ws_connect, signed_in_client)),
        "bob": (bob.id, await open_socket(ws_connect, bob_client)),
        "carol": (carol.id, await open_socket(ws_connect, carol_client)),
    }
    dave_socket = await open_socket(ws_connect, dave_client)

    response = await signed_in_client.delete(room_url(chat_id))

    assert response.status_code == 204
    assert set((await row_counts(db, chat_id)).values()) == {0}
    for user_id, socket in sockets.values():
        assert await next_event(socket) == {
            "type": "membership.revoked",
            "membership": {"chat_id": chat_id, "cause": "deleted"},
        }
        for connection in hub.topics[f"user:{user_id}"]:
            connection.queue.put_nowait('{"probe": 1}')
        assert (await next_event(socket)) == {"probe": 1}
    assert await next_event(dave_socket) == {
        "type": "invitation.deleted",
        "invitation": {"chat_id": chat_id},
    }
    assert f"chat:{chat_id}" not in hub.topics
    assert await row_counts(db, other_id) == other_before
    for _, socket in sockets.values():
        await socket.disconnect()
    await dave_socket.disconnect()


async def test_former_members_get_404_and_a_second_delete_answers_404(
    db, user, bob, carol, dave, erin, signed_in_client, bob_client
):
    chat_id = await fill_room(
        db,
        user,
        "general",
        signed_in_client,
        members=[carol],
        admin=bob,
        banned=erin,
        invitee=dave,
    )

    assert (await signed_in_client.delete(room_url(chat_id))).status_code == 204

    history = await bob_client.get(f"/api/v1/chats/{chat_id}/messages")
    posted = await bob_client.post(
        f"/api/v1/chats/{chat_id}/messages", json={"text": "hi", "client_msg_id": str(uuid.uuid4())}
    )
    members = await bob_client.get(f"/api/v1/chats/{chat_id}/members")
    for refused in (history, members, posted):
        assert refused.status_code == 404
        assert refused.json()["detail"] == "Chat not found"
    again = await signed_in_client.delete(room_url(chat_id))
    assert again.status_code == 404
    assert again.json()["detail"] == "Room not found"


async def test_an_admin_and_a_member_cannot_delete(
    db, user, bob, carol, dave, erin, signed_in_client, bob_client, carol_client
):
    chat_id = await fill_room(
        db,
        user,
        "general",
        signed_in_client,
        members=[carol],
        admin=bob,
        banned=erin,
        invitee=dave,
    )
    before = await row_counts(db, chat_id)

    for client in (bob_client, carol_client):
        response = await client.delete(room_url(chat_id))
        assert response.status_code == 403
        assert response.json()["detail"] == "Only the owner can delete the room"
    assert await row_counts(db, chat_id) == before


async def test_a_missing_room_answers_404(signed_in_client):
    response = await signed_in_client.delete(room_url(999999))

    assert response.status_code == 404
    assert response.json()["detail"] == "Room not found"


async def test_a_room_with_only_the_owner_and_no_messages_deletes(db, signed_in_client):
    chat_id = await make_room(signed_in_client, "general")

    response = await signed_in_client.delete(room_url(chat_id))

    assert response.status_code == 204
    assert set((await row_counts(db, chat_id)).values()) == {0}


async def test_the_delete_commits_before_the_revocation_is_published(
    db, signed_in_client, monkeypatch
):
    chat_id = await make_room(signed_in_client, "general")
    calls: list[str] = []
    commit, revoke = db.commit, hub.revoke_membership

    async def spy_commit() -> None:
        calls.append("commit")
        await commit()

    async def spy_revoke(*args) -> None:
        calls.append("revoke")
        await revoke(*args)

    monkeypatch.setattr(db, "commit", spy_commit)
    monkeypatch.setattr(hub, "revoke_membership", spy_revoke)

    response = await signed_in_client.delete(room_url(chat_id))

    assert response.status_code == 204
    assert calls == ["commit", "revoke"]


async def test_a_failing_revocation_is_logged_and_the_room_stays_deleted(
    db, signed_in_client, monkeypatch, caplog
):
    chat_id = await make_room(signed_in_client, "general")

    async def broken(*args) -> None:
        raise RuntimeError("hub down")

    monkeypatch.setattr(hub, "revoke_membership", broken)

    with caplog.at_level(logging.WARNING):
        response = await signed_in_client.delete(room_url(chat_id))

    assert response.status_code == 204
    assert "Post-commit step failed" in caplog.text
    assert set((await row_counts(db, chat_id)).values()) == {0}
