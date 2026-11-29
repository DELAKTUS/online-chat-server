from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.user_ban import UserBan as UserBanSchema
from app.schemas.user_ban import UserBanCreate
from app.services.user_ban import user_ban_service

router = APIRouter()


@router.post("/", response_model=UserBanSchema, status_code=201)
async def ban_user(
    obj_in: UserBanCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    if obj_in.username == user.username:
        raise HTTPException(status_code=422, detail="You cannot ban yourself")
    return await user_ban_service.ban(db, banner=user, obj_in=obj_in)


@router.get("/", response_model=list[UserBanSchema])
async def list_user_bans(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await user_ban_service.list_for_user(db, user=user)


@router.delete("/{user_id}", status_code=204, response_model=None)
async def unban_user(
    user_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await user_ban_service.unban(db, banner=user, banned_id=user_id)
