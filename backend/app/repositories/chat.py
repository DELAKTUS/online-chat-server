from pydantic import BaseModel
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import Chat
from app.repositories.base import BaseRepository


class ChatRepository(BaseRepository[Chat, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Chat)

    async def next_seq(self, db: AsyncSession, *, chat_id: int) -> int:
        stmt = (
            update(Chat)
            .where(Chat.id == chat_id)
            .values(last_seq=Chat.last_seq + 1)
            .returning(Chat.last_seq)
        )
        return (await db.execute(stmt)).scalar_one()


chat_repository = ChatRepository()
