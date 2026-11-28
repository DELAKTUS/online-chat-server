import asyncio
import os
import shutil
import uuid
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.core.config import settings
from app.models.attachment import Attachment
from app.models.user import User
from app.repositories.attachment import attachment_repository
from app.repositories.chat import chat_repository


def _write_blob(source: BinaryIO, path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as target:
        shutil.copyfileobj(source, target)
        return target.tell()


INLINE_IMAGE_TYPES = frozenset({"image/png", "image/jpeg", "image/gif", "image/webp"})


class AttachmentService:
    async def upload(
        self, db: AsyncSession, *, user: User, chat_id: int, upload: UploadFile
    ) -> Attachment:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not await policy.can_post(db, user_id=user.id, chat_id=chat_id):
            raise HTTPException(status_code=403, detail="You are not a member of this chat")
        key = uuid.uuid4()
        path = settings.UPLOAD_DIR / str(key)
        try:
            size = await asyncio.to_thread(_write_blob, upload.file, path)
            attachment = await attachment_repository.create(
                db,
                obj_in={
                    "chat_id": chat_id,
                    "uploader_id": user.id,
                    "storage_key": key,
                    "original_name": upload.filename,
                    "size": size,
                    "mime": "application/octet-stream",
                },
            )
            await db.commit()
        except BaseException:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            raise
        return attachment

    async def open_download(
        self, db: AsyncSession, *, user: User, attachment_id: int
    ) -> tuple[Attachment, Path, os.stat_result]:
        attachment = await attachment_repository.get(db, attachment_id)
        if attachment is None or attachment.message_seq is None:
            raise HTTPException(status_code=404, detail="Attachment not found")
        if not await policy.can_read_chat(db, user_id=user.id, chat_id=attachment.chat_id):
            raise HTTPException(status_code=403, detail="You are not a member of this chat")
        path = settings.UPLOAD_DIR / str(attachment.storage_key)
        try:
            stat = await asyncio.to_thread(os.stat, path)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="Attachment not found") from None
        return attachment, path, stat


attachment_service = AttachmentService()
