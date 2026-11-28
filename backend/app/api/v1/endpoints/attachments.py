from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.attachment import Attachment as AttachmentSchema
from app.services.attachment import INLINE_IMAGE_TYPES, attachment_service

router = APIRouter()


@router.post("", response_model=AttachmentSchema, status_code=201)
async def upload_attachment(
    chat_id: int = Form(ge=1, le=2147483647),
    file: UploadFile = File(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await attachment_service.upload(db, user=user, chat_id=chat_id, upload=file)


@router.delete("/{attachment_id}", status_code=204, response_model=None)
async def discard_attachment(
    attachment_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await attachment_service.discard(db, user=user, attachment_id=attachment_id)


@router.get("/{attachment_id}/file", response_model=None, response_class=FileResponse)
async def download_attachment(
    attachment_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    attachment, path, stat = await attachment_service.open_download(
        db, user=user, attachment_id=attachment_id
    )
    disposition = "inline" if attachment.mime in INLINE_IMAGE_TYPES else "attachment"
    return FileResponse(
        path,
        media_type=attachment.mime,
        stat_result=stat,
        headers={
            "Content-Disposition": (
                f"{disposition}; filename*=UTF-8''{quote(attachment.original_name, safe='')}"
            ),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-cache",
        },
    )
