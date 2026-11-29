import asyncio
import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import Chat
from app.models.message import Message
from app.models.user import User
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.message import message_repository
from app.repositories.user import user_repository
from app.schemas.message import MessageCreate, MessageUpdate
from app.services.message import message_service

SENDERS = 20


@pytest_asyncio.fixture(loop_scope="session")
async def committed_chat(db_engine):
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        users = [
            await user_repository.create(
                session,
                obj_in={"email": f"{name}@example.com", "username": name, "password_hash": "x"},
            )
            for name in ("alice", "bob")
        ]
        chat = await chat_repository.create(session, obj_in={"kind": "room"})
        for member in users:
            await chat_member_repository.create(
                session, obj_in={"chat_id": chat.id, "user_id": member.id, "role": "member"}
            )
        await session.commit()
        ids = chat.id, [member.id for member in users]
    try:
        yield ids
    finally:
        async with db_engine.begin() as connection:
            await connection.execute(
                text("TRUNCATE usernames, users, chats RESTART IDENTITY CASCADE")
            )


async def test_concurrent_sends_get_gapless_seqs(db_engine, committed_chat):
    chat_id, user_ids = committed_chat

    async def send(n: int) -> None:
        async with AsyncSession(db_engine, expire_on_commit=False) as session:
            sender = await session.get(User, user_ids[n % 2])
            await message_service.send(
                session,
                chat_id=chat_id,
                obj_in=MessageCreate(text=f"m{n}", client_msg_id=uuid.uuid4()),
                user=sender,
            )

    await asyncio.gather(*(send(n) for n in range(SENDERS)))

    async with AsyncSession(db_engine) as session:
        stored = list(
            await session.scalars(
                select(Message.seq).where(Message.chat_id == chat_id).order_by(Message.seq)
            )
        )
        last_seq = await session.scalar(select(Chat.last_seq).where(Chat.id == chat_id))
    assert stored == list(range(1, SENDERS + 1))
    assert last_seq == SENDERS


@pytest_asyncio.fixture(loop_scope="session")
async def committed_message(db_engine, committed_chat):
    chat_id, user_ids = committed_chat
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        seq = await chat_repository.next_seq(session, chat_id=chat_id)
        await message_repository.create(
            session,
            obj_in={
                "chat_id": chat_id,
                "seq": seq,
                "author_id": user_ids[0],
                "text": "original",
                "client_msg_id": uuid.uuid4(),
            },
        )
        await session.commit()
    return chat_id, user_ids[0], seq


async def stored_messages(db_engine, chat_id: int) -> int:
    async with AsyncSession(db_engine) as session:
        return len(list(await session.scalars(select(Message).where(Message.chat_id == chat_id))))


async def test_edit_waiting_on_a_delete_answers_404_once_the_delete_commits(
    db_engine, committed_message
):
    chat_id, author_id, seq = committed_message

    async with AsyncSession(db_engine, expire_on_commit=False) as deleter:
        locked = await message_repository.get_for_update(deleter, chat_id=chat_id, seq=seq)
        assert locked is not None

        async def edit_it() -> None:
            async with AsyncSession(db_engine, expire_on_commit=False) as session:
                author = await session.get(User, author_id)
                await message_service.edit_message(
                    session,
                    chat_id=chat_id,
                    seq=seq,
                    obj_in=MessageUpdate(text="edited"),
                    user=author,
                )

        editing = asyncio.create_task(edit_it())
        await asyncio.sleep(0.3)
        assert not editing.done()

        await deleter.delete(locked)
        await deleter.commit()

    with pytest.raises(HTTPException) as raised:
        await asyncio.wait_for(editing, 5)
    assert (raised.value.status_code, raised.value.detail) == (
        404,
        "This message no longer exists",
    )


async def test_edit_answers_404_when_the_message_is_deleted_before_the_re_read(
    db_engine, committed_message, monkeypatch
):
    chat_id, author_id, seq = committed_message
    get_loaded = message_repository.get_loaded

    async def get_loaded_after_delete(db, *, chat_id, seq):
        async with db_engine.begin() as connection:
            await connection.execute(text("DELETE FROM messages"))
        return await get_loaded(db, chat_id=chat_id, seq=seq)

    monkeypatch.setattr(message_repository, "get_loaded", get_loaded_after_delete)

    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        author = await session.get(User, author_id)
        with pytest.raises(HTTPException) as raised:
            await message_service.edit_message(
                session,
                chat_id=chat_id,
                seq=seq,
                obj_in=MessageUpdate(text="edited"),
                user=author,
            )

    assert (raised.value.status_code, raised.value.detail) == (
        404,
        "This message no longer exists",
    )


async def test_two_concurrent_deletes_end_in_one_success_and_one_404(db_engine, committed_message):
    chat_id, author_id, seq = committed_message

    async def delete_it() -> None:
        async with AsyncSession(db_engine, expire_on_commit=False) as session:
            author = await session.get(User, author_id)
            await message_service.delete_message(session, chat_id=chat_id, seq=seq, user=author)

    results = await asyncio.gather(delete_it(), delete_it(), return_exceptions=True)

    failures = [result for result in results if result is not None]
    assert len(failures) == 1
    assert isinstance(failures[0], HTTPException)
    assert failures[0].status_code == 404
    assert await stored_messages(db_engine, chat_id) == 0
