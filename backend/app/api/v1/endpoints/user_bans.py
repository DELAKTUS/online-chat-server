from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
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
