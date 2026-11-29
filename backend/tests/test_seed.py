import logging
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.models.attachment import Attachment
from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friend_request import FriendRequest
from app.models.message import Message
from app.models.room import Room
from app.models.room_ban import RoomBan
from app.models.user import User
from app.models.user_ban import UserBan
from app.repositories.room import room_repository
from app.repositories.user import user_repository
from app.seed import seed
from tests.test_api.test_room_membership import make_room
from tests.test_api.test_users import delete_account

NAMES = ["alice", "bob", "carol", "dave", "eve"]
CHATS_URL = "/api/v1/chats/"
MESSAGES_URL = "/api/v1/chats/{chat_id}/messages"


async def count(db, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def test_seed_creates_five_users_who_can_sign_in(db, client):
    await seed(db)

    users = (await db.execute(select(User.username, User.email).order_by(User.id))).all()
    assert [tuple(row) for row in users] == [(name, f"{name}@chat.test") for name in NAMES]
    for name in NAMES:
        response = await client.post(
            "/api/v1/auth/login", json={"email": f"{name}@chat.test", "password": "demo-pass"}
        )
        assert response.status_code == 200


async def test_seed_creates_a_public_room_owned_by_carol_with_everyone_in_it(db):
    await seed(db)

    room = await room_repository.get_by_name(db, name="general")
    assert room is not None
    assert (room.visibility, room.owner.username) == ("public", "carol")
    members = (
        await db.execute(
            select(User.username, ChatMember.role)
            .join(ChatMember, ChatMember.user_id == User.id)
            .where(ChatMember.chat_id == room.chat_id)
        )
    ).all()
    assert {tuple(row) for row in members} == {
        ("carol", "admin"),
        *((name, "member") for name in NAMES if name != "carol"),
    }
    assert await count(db, Room) == 1
    assert await count(db, DmPair) == 0
    assert await count(db, Attachment) == 0
    assert await count(db, RoomBan) == 0
    assert await count(db, UserBan) == 0


async def test_seed_fills_the_room_with_a_year_of_numbered_messages(db):
    await seed(db)

    room = await room_repository.get_by_name(db, name="general")
    assert room is not None
    rows = (
        await db.execute(
            select(Message.seq, Message.text, User.username)
            .join(User, User.id == Message.author_id)
            .where(Message.chat_id == room.chat_id)
            .order_by(Message.seq)
        )
    ).all()
    assert [row.seq for row in rows] == list(range(1, 10501))
    assert [(row.text, row.username) for row in (rows[0], rows[1], rows[5])] == [
        ("Message 1 of 10,500", "alice"),
        ("Message 2 of 10,500", "bob"),
        ("Message 6 of 10,500", "alice"),
    ]
    assert rows[999].text == "Message 1,000 of 10,500"
    assert (rows[10499].text, rows[10499].username) == ("Message 10,500 of 10,500", "eve")

    stamps = select(
        Message.created_at,
        func.lag(Message.created_at).over(order_by=Message.seq).label("previous"),
    ).where(Message.chat_id == room.chat_id)
    stamped = stamps.subquery()
    not_rising = select(func.count()).where(stamped.c.created_at <= stamped.c.previous)
    assert await db.scalar(not_rising) == 0
    now = await db.scalar(select(func.now()))
    oldest, newest = (
        await db.execute(
            select(func.min(Message.created_at), func.max(Message.created_at)).where(
                Message.chat_id == room.chat_id
            )
        )
    ).one()
    assert now - timedelta(days=367) <= oldest <= now - timedelta(days=300)
    assert newest <= now


async def test_seed_leaves_nobody_unread_and_the_next_message_gets_the_next_seq(db, client):
    await seed(db)

    room = await room_repository.get_by_name(db, name="general")
    assert room is not None
    assert await db.scalar(select(Chat.last_seq).where(Chat.id == room.chat_id)) == 10500
    cursors = await db.scalars(
        select(ChatMember.last_read_seq).where(ChatMember.chat_id == room.chat_id)
    )
    assert list(cursors) == [10500] * 5
    login = await client.post(
        "/api/v1/auth/login", json={"email": "alice@chat.test", "password": "demo-pass"}
    )
    assert login.status_code == 200
    item = next(
        item for item in (await client.get(CHATS_URL)).json() if item["chat_id"] == room.chat_id
    )
    assert item["unread_count"] == 0

    response = await client.post(
        MESSAGES_URL.format(chat_id=room.chat_id),
        json={"text": "next", "client_msg_id": "6f1b6b0e-0f0e-4f43-9b5c-2d1d0f6f0001"},
    )

    assert response.status_code == 201
    assert response.json()["seq"] == 10501


async def test_seed_leaves_one_pending_request_from_bob_to_alice(db):
    await seed(db)

    rows = (
        await db.execute(
            select(FriendRequest.sender_id, FriendRequest.recipient_id, FriendRequest.text)
        )
    ).all()
    ids = dict((await db.execute(select(User.username, User.id))).all())
    assert [tuple(row) for row in rows] == [(ids["bob"], ids["alice"], None)]


async def test_seed_logs_what_it_created(db, caplog):
    caplog.set_level(logging.INFO)

    await seed(db)

    assert "Demo data created" in caplog.messages
    for name in NAMES:
        assert f"{name}@chat.test / demo-pass" in caplog.messages


async def test_a_second_run_reports_the_data_present_and_writes_nothing(db, caplog):
    await seed(db)
    before = [await count(db, model) for model in (User, Message, FriendRequest, ChatMember)]
    caplog.set_level(logging.INFO)
    caplog.clear()

    await seed(db)

    assert [await count(db, model) for model in (User, Message, FriendRequest, ChatMember)] == (
        before
    )
    assert "Demo data already present" in caplog.messages
    assert "Demo data created" not in caplog.messages
    for name in NAMES:
        assert f"{name}@chat.test / demo-pass" in caplog.messages


async def assert_refused(db, caplog, message: str, users_left: int) -> None:
    with pytest.raises(SystemExit) as refusal:
        await seed(db)

    assert refusal.value.code == 1
    assert message in caplog.messages
    assert await count(db, User) == users_left
    assert await count(db, Room) == (1 if "room" in message else 0)
    assert await count(db, Message) == 0
    assert await count(db, FriendRequest) == 0


async def test_a_taken_username_rolls_everything_back_and_is_named(db, dave, caplog):
    await assert_refused(db, caplog, "Demo data conflict: dave: Username already taken", 1)


async def test_a_taken_email_rolls_everything_back_and_is_named(db, caplog):
    await user_repository.create(
        db, obj_in={"email": "carol@chat.test", "username": "zed", "password_hash": "x"}
    )
    await db.commit()

    await assert_refused(db, caplog, "Demo data conflict: carol: Email already registered", 1)


async def test_a_retired_username_is_a_conflict(db, signed_in_user, caplog):
    _, http = await signed_in_user("eve")
    assert (await delete_account(http, "correct-horse-battery")).status_code == 204

    await assert_refused(db, caplog, "Demo data conflict: eve: Username already taken", 0)


async def test_a_room_named_general_owned_by_someone_else_is_a_conflict(
    db, bob, bob_client, caplog
):
    await make_room(bob_client, "general")

    await assert_refused(db, caplog, "Demo data conflict: room general already exists", 1)
