import asyncio
import logging
import os
import struct
import uuid
from pathlib import Path, PurePosixPath
from typing import BinaryIO

import psycopg
from fastapi import HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.core.config import settings
from app.models.attachment import Attachment
from app.models.user import User
from app.repositories.attachment import attachment_repository
from app.repositories.chat import chat_repository

INLINE_IMAGE_TYPES = frozenset({"image/png", "image/jpeg", "image/gif", "image/webp"})
HEIF_BRANDS = frozenset({b"heic", b"heix", b"mif1", b"msf1", b"avif", b"avis"})
BMP_DIB_SIZES = frozenset({12, 40, 52, 56, 64, 108, 124})
CHUNK = 64 * 1024

logger = logging.getLogger(__name__)


class UploadTooLarge(Exception):
    def __init__(self, *, is_image: bool) -> None:
        super().__init__()
        self.is_image = is_image


def sniff_image(head: bytes, name: str, declared: str | None) -> str | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if (
        head[:2] == b"BM"
        and len(head) >= 18
        and struct.unpack_from("<I", head, 14)[0] in BMP_DIB_SIZES
    ):
        return "image/bmp"
    if head[:4] in (b"II*\0", b"MM\0*"):
        return "image/tiff"
    if head[:4] == b"\0\0\1\0" and len(head) >= 6 and int.from_bytes(head[4:6], "little") > 0:
        return "image/x-icon"
    if head[4:8] == b"ftyp":
        box = min(int.from_bytes(head[:4], "big"), len(head))
        brands = {head[8:12]} | {head[i : i + 4] for i in range(16, box - 3, 4)}
        if brands & HEIF_BRANDS:
            return "image/avif" if brands & {b"avif", b"avis"} else "image/heic"
    if name.lower().endswith(".svg") or declared == "image/svg+xml":
        return "image/svg+xml"
    return None


def store_blob(
    src: BinaryIO,
    dest: Path,
    *,
    name: str,
    declared: str | None,
    file_max: int,
    image_max: int,
) -> tuple[str, int]:
    head = src.read(CHUNK)
    image = sniff_image(head, name, declared)
    limit = image_max if image else file_max
    size = 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as out:
        try:
            chunk = head
            while chunk:
                size += len(chunk)
                if size > limit:
                    raise UploadTooLarge(is_image=image is not None)
                out.write(chunk)
                chunk = src.read(CHUNK)
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
    return image or "application/octet-stream", size


def clean_name(name: str | None) -> str:
    last = PurePosixPath((name or "").replace("\\", "/")).name
    kept = "".join(c for c in last if c >= " " and c != "\x7f")
    return kept[:255] or "file"


class AttachmentService:
    async def upload(
        self, db: AsyncSession, *, user: User, chat_id: int, upload: UploadFile
    ) -> Attachment:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        refusal = await policy.post_refusal(db, user_id=user.id, chat_id=chat_id)
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        name = clean_name(upload.filename)
        key = uuid.uuid4()
        path = settings.UPLOAD_DIR / str(key)
        try:
            mime, size = await asyncio.to_thread(
                store_blob,
                upload.file,
                path,
                name=name,
                declared=upload.content_type,
                file_max=settings.MAX_FILE_BYTES,
                image_max=settings.MAX_IMAGE_BYTES,
            )
            attachment = await attachment_repository.create(
                db,
                obj_in={
                    "chat_id": chat_id,
                    "uploader_id": user.id,
                    "storage_key": key,
                    "original_name": name,
                    "size": size,
                    "mime": mime,
                },
            )
        except UploadTooLarge as exc:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"{name} is an image larger than 3 MB"
                    if exc.is_image
                    else f"{name} is larger than 20 MB"
                ),
            ) from None
        except IntegrityError as exc:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            if not isinstance(exc.orig, psycopg.errors.ForeignKeyViolation):
                raise
            await db.rollback()
            raise HTTPException(status_code=404, detail="Chat not found") from None
        except BaseException:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            raise
        # A failed commit acknowledgment leaves the sweep to reconcile the blob.
        await db.commit()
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

    async def discard(self, db: AsyncSession, *, user: User, attachment_id: int) -> None:
        attachment = await attachment_repository.get_for_update(db, attachment_id=attachment_id)
        if attachment is None or not policy.can_use_upload(
            user_id=user.id, uploader_id=attachment.uploader_id
        ):
            raise HTTPException(status_code=404, detail="Attachment not found")
        if attachment.sent_at is not None:
            raise HTTPException(status_code=409, detail="Attachment already sent")
        key = attachment.storage_key
        await attachment_repository.remove(db, id=attachment_id)
        await db.commit()
        try:
            await asyncio.to_thread((settings.UPLOAD_DIR / str(key)).unlink, missing_ok=True)
        except OSError:
            logger.warning("Could not remove blob %s after discard", key, exc_info=True)

    async def sweep(self, db: AsyncSession) -> None:
        await attachment_repository.delete_stale_pending(
            db, older_than_hours=settings.PENDING_UPLOAD_TTL_HOURS
        )
        await db.commit()
        names = await asyncio.to_thread(list, settings.UPLOAD_DIR.glob("*"))
        blobs = {}
        for path in names:
            try:
                key = uuid.UUID(path.name)
            except ValueError:
                continue
            if str(key) == path.name:
                blobs[key] = path
        known = await attachment_repository.existing_keys(db, keys=list(blobs))
        for key, path in blobs.items():
            if key in known:
                continue
            try:
                await asyncio.to_thread(path.unlink, missing_ok=True)
            except OSError:
                logger.warning("Could not remove orphan blob %s", key, exc_info=True)


attachment_service = AttachmentService()
