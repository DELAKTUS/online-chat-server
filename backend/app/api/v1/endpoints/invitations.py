from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.room import Room as RoomSchema
from app.schemas.room_invitation import Invitation as InvitationSchema
from app.services.room_invitation import room_invitation_service

router = APIRouter()


@router.get("/", response_model=list[InvitationSchema])
async def list_invitations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_invitation_service.list_for_user(db, user=user)


@router.post("/{chat_id}/accept", response_model=RoomSchema, status_code=201)
async def accept_invitation(
    chat_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_invitation_service.accept(db, chat_id=chat_id, user=user)


@router.delete("/{chat_id}", status_code=204, response_model=None)
async def decline_invitation(
    chat_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await room_invitation_service.decline(db, chat_id=chat_id, user=user)
