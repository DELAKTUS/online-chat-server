import pytest_asyncio

from app import policy
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository


async def make_chat(db, *member_ids: int) -> int:
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    for member_id in member_ids:
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat.id, "user_id": member_id, "role": "member"}
        )
    await db.commit()
    return chat.id


@pytest_asyncio.fixture(loop_scope="session")
async def shared_chat_id(db, user):
    return await make_chat(db, user.id)


async def test_member_can_read_and_post(db, user, shared_chat_id):
    assert await policy.can_read_chat(db, user_id=user.id, chat_id=shared_chat_id)
    assert await policy.can_post(db, user_id=user.id, chat_id=shared_chat_id)


async def test_non_member_cannot_read_or_post(db, bob, shared_chat_id):
    assert not await policy.can_read_chat(db, user_id=bob.id, chat_id=shared_chat_id)
    assert not await policy.can_post(db, user_id=bob.id, chat_id=shared_chat_id)


async def test_readable_chat_ids_are_only_the_callers_chats(db, user, bob, shared_chat_id):
    await make_chat(db, bob.id)
    assert await policy.readable_chat_ids(db, user_id=user.id) == [shared_chat_id]
