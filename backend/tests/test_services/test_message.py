import asyncio
import uuid

import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import Chat
from app.models.message import Message
from app.models.user import User
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.user import user_repository
from app.schemas.message import MessageCreate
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
            await connection.execute(text("TRUNCATE users, chats RESTART IDENTITY CASCADE"))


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
