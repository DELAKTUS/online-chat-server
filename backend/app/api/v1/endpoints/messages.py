from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.message import Message as MessageSchema
from app.schemas.message import MessageCreate
from app.services.message import message_service

router = APIRouter()


@router.post("/{chat_id}/messages", response_model=MessageSchema, status_code=201)
async def send_message(
    chat_id: int,
    obj_in: MessageCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await message_service.send(db, chat_id=chat_id, obj_in=obj_in, user=user)
