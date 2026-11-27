from pydantic import BaseModel
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat_member import ChatMember
from app.repositories.base import BaseRepository


class ChatMemberRepository(BaseRepository[ChatMember, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(ChatMember)

    async def chat_ids_for_user(self, db: AsyncSession, *, user_id: int) -> list[int]:
        stmt = select(ChatMember.chat_id).where(ChatMember.user_id == user_id)
        return list(await db.scalars(stmt))

    async def exists(self, db: AsyncSession, *, chat_id: int, user_id: int) -> bool:
        stmt = select(exists().where(ChatMember.chat_id == chat_id, ChatMember.user_id == user_id))
        return bool(await db.scalar(stmt))

    async def count_by_chats(self, db: AsyncSession, *, chat_ids: list[int]) -> dict[int, int]:
        stmt = (
            select(ChatMember.chat_id, func.count())
            .where(ChatMember.chat_id.in_(chat_ids))
            .group_by(ChatMember.chat_id)
        )
        return {chat_id: count for chat_id, count in await db.execute(stmt)}

    async def member_chat_ids(
        self, db: AsyncSession, *, user_id: int, chat_ids: list[int]
    ) -> set[int]:
        stmt = select(ChatMember.chat_id).where(
            ChatMember.user_id == user_id, ChatMember.chat_id.in_(chat_ids)
        )
        return set(await db.scalars(stmt))


chat_member_repository = ChatMemberRepository()
