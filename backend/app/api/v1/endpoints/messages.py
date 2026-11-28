from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.message import Message as MessageSchema
from app.schemas.message import MessageCreate, MessagePage, MessageUpdate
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


@router.patch("/{chat_id}/messages/{seq}", response_model=MessageSchema)
async def edit_message(
    chat_id: int,
    obj_in: MessageUpdate,
    seq: int = Path(ge=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await message_service.edit_message(
        db, chat_id=chat_id, seq=seq, obj_in=obj_in, user=user
    )


@router.delete("/{chat_id}/messages/{seq}", status_code=204, response_model=None)
async def delete_message(
    chat_id: int,
    seq: int = Path(ge=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await message_service.delete_message(db, chat_id=chat_id, seq=seq, user=user)


@router.get("/{chat_id}/messages", response_model=MessagePage)
async def list_messages(
    chat_id: int,
    before_seq: int | None = Query(None, ge=1),
    after_seq: int | None = Query(None, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    if before_seq is not None and after_seq is not None:
        raise HTTPException(status_code=422, detail="Use before_seq or after_seq, not both")
    return await message_service.history(
        db, chat_id=chat_id, before_seq=before_seq, after_seq=after_seq, limit=limit, user=user
    )
