from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attachment import Attachment
from app.repositories.base import BaseRepository


class AttachmentRepository(BaseRepository[Attachment, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Attachment)

    async def get_for_update(self, db: AsyncSession, *, attachment_id: int) -> Attachment | None:
        stmt = select(Attachment).where(Attachment.id == attachment_id).with_for_update()
        return await db.scalar(stmt)

    async def get_by_message(
        self, db: AsyncSession, *, chat_id: int, seq: int
    ) -> Attachment | None:
        stmt = select(Attachment).where(
            Attachment.chat_id == chat_id, Attachment.message_seq == seq
        )
        return await db.scalar(stmt)


attachment_repository = AttachmentRepository()
