from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.chat import ChatKind, ChatListItem
from app.schemas.member import Member
from app.schemas.room import Room as RoomSchema
from app.schemas.user import UserRef
from app.services.chat import chat_service

router = APIRouter()


@router.get("/", response_model=list[ChatListItem])
async def list_chats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    chats = await chat_service.list_for_user(db, user_id=user.id)
    return [
        ChatListItem(
            chat_id=chat.id,
            kind=ChatKind(chat.kind),
            room=RoomSchema.model_validate(room) if room else None,
            partner_id=partner.id if partner else None,
            partner=UserRef.model_validate(partner) if partner else None,
            can_post=can_post,
            last_read_seq=last_read_seq,
            unread_count=unread_count,
        )
        for chat, room, last_read_seq, unread_count, partner, can_post in chats
    ]


@router.get("/{chat_id}/members", response_model=list[Member])
async def list_members(
    chat_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    rows = await chat_service.list_members(db, chat_id=chat_id, user=user)
    return [Member.model_validate(row) for row in rows]
