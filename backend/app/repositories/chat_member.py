from pydantic import BaseModel
from sqlalchemy import exists, select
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


chat_member_repository = ChatMemberRepository()
