from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat_member import ChatMember
from app.repositories.base import BaseRepository


class ChatMemberRepository(BaseRepository[ChatMember, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(ChatMember)

    async def chat_ids_for_user(self, db: AsyncSession, *, user_id: int) -> list[int]:
        stmt = select(ChatMember.chat_id).where(ChatMember.user_id == user_id)
        return list(await db.scalars(stmt))


chat_member_repository = ChatMemberRepository()
