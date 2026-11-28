import uuid
from datetime import timedelta

from pydantic import BaseModel
from sqlalchemy import delete, func, select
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

    async def delete_stale_pending(self, db: AsyncSession, *, older_than_hours: int) -> None:
        await db.execute(
            delete(Attachment).where(
                Attachment.sent_at.is_(None),
                Attachment.created_at < func.now() - timedelta(hours=older_than_hours),
            )
        )

    async def storage_keys_by_chat(self, db: AsyncSession, *, chat_id: int) -> list[uuid.UUID]:
        stmt = select(Attachment.storage_key).where(Attachment.chat_id == chat_id)
        return list(await db.scalars(stmt))

    async def existing_keys(self, db: AsyncSession, *, keys: list[uuid.UUID]) -> set[uuid.UUID]:
        stmt = select(Attachment.storage_key).where(Attachment.storage_key.in_(keys))
        return set(await db.scalars(stmt))


attachment_repository = AttachmentRepository()
