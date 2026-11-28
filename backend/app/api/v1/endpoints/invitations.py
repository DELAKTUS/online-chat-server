from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.room_invitation import Invitation as InvitationSchema
from app.services.room_invitation import room_invitation_service

router = APIRouter()


@router.get("/", response_model=list[InvitationSchema])
async def list_invitations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_invitation_service.list_for_user(db, user=user)
