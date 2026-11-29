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
from app.repositories.room_ban import room_ban_repository
from app.repositories.room_invitation import room_invitation_repository
from app.schemas.room import RoomCreate
from app.services.room import room_service
from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_room_membership import ROOMS_URL, make_room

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


def room_call(command: str, chat_id: int, **args: object):
    return call(command, {"room": f"room-{chat_id}", "service": "conference.a.chat.test", **args})


async def create_public_room(
    client, xmpp_calls, name: str = "lobby", description: str = "hi"
) -> int:
    chat_id = await make_room(client, name)
    await client.put(
        f"{ROOMS_URL}{chat_id}",
        json={"name": name, "description": description, "visibility": "public"},
    )
    xmpp_calls.reset_mock()
    return chat_id


async def save(client, chat_id: int, name: str, description: str, visibility: str):
    response = await client.put(
        f"{ROOMS_URL}{chat_id}",
        json={"name": name, "description": description, "visibility": visibility},
    )
    assert response.status_code == 200


async def test_a_rename_changes_only_the_muc_title(signed_in_client, xmpp_calls):
    chat_id = await create_public_room(signed_in_client, xmpp_calls)

    await save(signed_in_client, chat_id, "hall", "hi", "public")

    assert xmpp_calls.await_args_list == [
        room_call("change_room_option", chat_id, option="title", value="hall")
    ]


async def test_a_description_change_changes_only_the_muc_description(signed_in_client, xmpp_calls):
    chat_id = await create_public_room(signed_in_client, xmpp_calls)

    await save(signed_in_client, chat_id, "lobby", "new text", "public")

    assert xmpp_calls.await_args_list == [
        room_call("change_room_option", chat_id, option="description", value="new text")
    ]


async def test_making_a_room_private_destroys_the_muc(signed_in_client, xmpp_calls):
    chat_id = await create_public_room(signed_in_client, xmpp_calls)

    await save(signed_in_client, chat_id, "lobby", "hi", "private")

    assert xmpp_calls.await_args_list == [room_call("destroy_room", chat_id)]


async def test_making_a_room_public_creates_the_muc_and_outcasts_its_banned_users(
    db, user, bob, signed_in_client, xmpp_calls
):
    chat_id = await make_room(signed_in_client, "lobby", "private")
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "banned_by": user.id}
    )
    await db.commit()
    xmpp_calls.reset_mock()

    await save(signed_in_client, chat_id, "lobby", "hi", "public")

    assert xmpp_calls.await_args_list == [
        create_room_call(chat_id, "lobby", "hi"),
        room_call(
            "set_room_affiliation",
            chat_id,
            user="bob",
            host="a.chat.test",
            affiliation="outcast",
        ),
    ]


async def test_a_private_room_saved_as_private_makes_no_xmpp_call(signed_in_client, xmpp_calls):
    chat_id = await make_room(signed_in_client, "lobby", "private")
    xmpp_calls.reset_mock()

    await save(signed_in_client, chat_id, "hall", "new text", "private")

    assert xmpp_calls.await_args_list == []


async def test_deleting_a_public_room_destroys_its_muc_only_after_the_commit_work(
    db, user, xmpp_calls
):
    room, _ = await room_service.create_write_step(db, obj_in=RoomCreate(name="lobby"), user=user)
    await db.commit()
    xmpp_calls.reset_mock()
    await room_repository.get_for_update(db, chat_id=room.chat_id)
    work = await room_service.delete_write_step(db, chat_id=room.chat_id)

    assert xmpp_calls.await_args_list == []
    await work()
    assert xmpp_calls.await_args_list == [room_call("destroy_room", room.chat_id)]


async def test_deleting_a_private_room_makes_no_xmpp_call(db, user, xmpp_calls):
    room, _ = await room_service.create_write_step(
        db, obj_in=RoomCreate(name="lobby", visibility="private"), user=user
    )
    await db.commit()
    await room_repository.get_for_update(db, chat_id=room.chat_id)
    work = await room_service.delete_write_step(db, chat_id=room.chat_id)

    await work()

    assert xmpp_calls.await_args_list == []


async def test_settings_and_delete_succeed_when_every_xmpp_call_fails(signed_in_client, xmpp_calls):
    chat_id = await create_public_room(signed_in_client, xmpp_calls)
    xmpp_calls.side_effect = XmppUnavailable("down")

    await save(signed_in_client, chat_id, "hall", "other", "public")
    await save(signed_in_client, chat_id, "hall", "other", "private")
    await save(signed_in_client, chat_id, "hall", "other", "public")
    response = await signed_in_client.delete(f"{ROOMS_URL}{chat_id}")

    assert response.status_code == 204


async def test_banned_usernames_are_grouped_by_room_in_one_query(db, user, bob, carol):
    first = await make_room_row(db, user, "first")
    second = await make_room_row(db, user, "second")
    for chat_id, banned in ((first, bob), (second, carol)):
        await room_ban_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": banned.id, "banned_by": user.id}
        )
    await db.commit()

    assert await room_ban_repository.banned_usernames_by_room(db, chat_ids=[first]) == {
        first: {"bob"}
    }
    assert await room_ban_repository.banned_usernames_by_room(db, chat_ids=[first, second]) == {
        first: {"bob"},
        second: {"carol"},
    }


async def make_room_row(db, user, name: str) -> int:
    room, _ = await room_service.create_write_step(db, obj_in=RoomCreate(name=name), user=user)
    await db.commit()
    return room.chat_id
