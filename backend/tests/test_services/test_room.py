from unittest.mock import call

from sqlalchemy import func, select

from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.message import Message
from app.models.room import Room
from app.models.room_invitation import RoomInvitation
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_invitation import room_invitation_repository
from app.schemas.room import RoomCreate
from app.services.room import room_service
from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_room_membership import ROOMS_URL

TABLES = (
    (Chat, Chat.id),
    (Room, Room.chat_id),
    (ChatMember, ChatMember.chat_id),
    (Message, Message.chat_id),
    (RoomInvitation, RoomInvitation.chat_id),
)


async def row_counts(db, chat_id: int) -> list[int]:
    return [
        await db.scalar(select(func.count()).select_from(model).where(column == chat_id))
        for model, column in TABLES
    ]


async def test_delete_write_step_leaves_the_commit_to_its_caller(
    db, user, bob, carol, add_message, monkeypatch
):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    for member, role in ((user, "admin"), (bob, "member")):
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": role}
        )
    await room_repository.create(
        db,
        obj_in={
            "chat_id": chat_id,
            "name": "core-team",
            "visibility": "private",
            "owner_id": user.id,
        },
    )
    await room_invitation_repository.create(
        db, obj_in={"chat_id": chat_id, "invitee_id": carol.id, "inviter_id": user.id}
    )
    await db.commit()
    await add_message(chat_id, user.id)
    await add_message(chat_id, bob.id)
    commits: list[str] = []
    commit = db.commit

    async def spy_commit() -> None:
        commits.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    await room_repository.get_for_update(db, chat_id=chat_id)
    await room_service.delete_write_step(db, chat_id=chat_id)

    assert commits == []
    assert await row_counts(db, chat_id) == [0, 0, 0, 0, 0]
    await db.rollback()
    assert await row_counts(db, chat_id) == [1, 1, 2, 2, 1]


def create_room_call(chat_id: int, title: str, description: str):
    return call(
        "create_room_with_opts",
        {
            "room": f"room-{chat_id}",
            "service": "conference.a.chat.test",
            "host": "a.chat.test",
            "options": [
                {"name": "title", "value": title},
                {"name": "description", "value": description},
            ],
        },
    )


async def test_a_public_room_becomes_a_muc_only_when_the_after_commit_work_runs(
    db, user, xmpp_calls
):
    room, work = await room_service.create_write_step(
        db, obj_in=RoomCreate(name="lobby", description="hi"), user=user
    )

    assert xmpp_calls.await_args_list == []
    await work()
    assert xmpp_calls.await_args_list == [create_room_call(room.chat_id, "lobby", "hi")]


async def test_a_private_room_creates_no_muc(db, user, xmpp_calls):
    _, work = await room_service.create_write_step(
        db, obj_in=RoomCreate(name="lobby", visibility="private"), user=user
    )

    await work()

    assert xmpp_calls.await_args_list == []


async def test_a_room_is_created_when_every_xmpp_call_fails(db, user, signed_in_client, xmpp_calls):
    xmpp_calls.side_effect = XmppUnavailable("down")

    response = await signed_in_client.post(ROOMS_URL, json={"name": "lobby"})

    assert response.status_code == 201
    assert await room_repository.get(db, response.json()["chat_id"]) is not None
