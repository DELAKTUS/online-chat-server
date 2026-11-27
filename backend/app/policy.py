from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.chat_member import chat_member_repository
from app.repositories.room_ban import room_ban_repository


async def readable_chat_ids(db: AsyncSession, *, user_id: int) -> list[int]:
    return await chat_member_repository.chat_ids_for_user(db, user_id=user_id)


async def can_read_chat(db: AsyncSession, *, user_id: int, chat_id: int) -> bool:
    return await chat_member_repository.exists(db, chat_id=chat_id, user_id=user_id)


async def can_post(db: AsyncSession, *, user_id: int, chat_id: int) -> bool:
    return await can_read_chat(db, user_id=user_id, chat_id=chat_id)


async def banned_room_ids(db: AsyncSession, *, user_id: int, chat_ids: list[int]) -> set[int]:
    return await room_ban_repository.banned_chat_ids(db, user_id=user_id, chat_ids=chat_ids)
