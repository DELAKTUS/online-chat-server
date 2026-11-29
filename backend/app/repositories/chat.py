from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import Chat
from app.repositories.base import BaseRepository


class ChatRepository(BaseRepository[Chat, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Chat)

    async def last_seq(self, db: AsyncSession, *, chat_id: int) -> int:
        return (await db.execute(select(Chat.last_seq).where(Chat.id == chat_id))).scalar_one()

    async def next_seq(self, db: AsyncSession, *, chat_id: int) -> int:
        stmt = (
            update(Chat)
            .where(Chat.id == chat_id)
            .values(last_seq=Chat.last_seq + 1)
            .returning(Chat.last_seq)
        )
        return (await db.execute(stmt)).scalar_one()

    async def set_last_seq(self, db: AsyncSession, *, chat_id: int, seq: int) -> None:
        await db.execute(update(Chat).where(Chat.id == chat_id).values(last_seq=seq))

    async def delete_chat(self, db: AsyncSession, *, chat_id: int) -> None:
        await db.execute(delete(Chat).where(Chat.id == chat_id))


chat_repository = ChatRepository()
