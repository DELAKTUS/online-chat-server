from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.message import Message
from app.repositories.base import BaseRepository

LOADERS = (
    joinedload(Message.author),
    joinedload(Message.reply_to).joinedload(Message.author),
    joinedload(Message.reply_to).joinedload(Message.attachment),
    joinedload(Message.attachment),
)


class MessageRepository(BaseRepository[Message, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Message)

    async def get_page(
        self,
        db: AsyncSession,
        *,
        chat_id: int,
        before_seq: int | None,
        after_seq: int | None,
        limit: int,
    ) -> list[Message]:
        stmt = select(Message).where(Message.chat_id == chat_id).options(*LOADERS)
        if after_seq is not None:
            stmt = stmt.where(Message.seq > after_seq).order_by(Message.seq)
        else:
            if before_seq is not None:
                stmt = stmt.where(Message.seq < before_seq)
            stmt = stmt.order_by(Message.seq.desc())
        return list(await db.scalars(stmt.limit(limit + 1)))

    async def get_for_update(self, db: AsyncSession, *, chat_id: int, seq: int) -> Message | None:
        stmt = (
            select(Message).where(Message.chat_id == chat_id, Message.seq == seq).with_for_update()
        )
        return await db.scalar(stmt)

    async def get_loaded(self, db: AsyncSession, *, chat_id: int, seq: int) -> Message | None:
        stmt = (
            select(Message)
            .where(Message.chat_id == chat_id, Message.seq == seq)
            .options(*LOADERS)
            .execution_options(populate_existing=True)
        )
        return await db.scalar(stmt)


message_repository = MessageRepository()
