from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.attachment import Attachment as AttachmentSchema
from app.services.attachment import attachment_service

router = APIRouter()


@router.post("", response_model=AttachmentSchema, status_code=201)
async def upload_attachment(
    chat_id: int = Form(ge=1, le=2147483647),
    file: UploadFile = File(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await attachment_service.upload(db, user=user, chat_id=chat_id, upload=file)
