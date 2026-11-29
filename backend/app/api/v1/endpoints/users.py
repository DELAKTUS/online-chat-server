from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.core.config import settings
from app.db.base import get_db
from app.models.user import User
from app.schemas.user import AccountDelete, OwnedRoom, PasswordChange
from app.schemas.user import User as UserSchema
from app.services.user import user_service

router = APIRouter()


@router.get("/me", response_model=UserSchema)
async def read_me(user: User = Depends(current_user)):
    return user


@router.delete("/me", status_code=204, response_model=None)
async def delete_account(
    obj_in: AccountDelete,
    response: Response,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await user_service.delete_account(db, user=user, obj_in=obj_in)
    response.delete_cookie(
        settings.SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
    )


@router.get("/me/owned-rooms", response_model=list[OwnedRoom])
async def owned_rooms(user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    return await user_service.owned_rooms(db, user=user)


@router.post("/me/password", status_code=204, response_model=None)
async def change_password(
    obj_in: PasswordChange,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await user_service.change_password(db, user=user, obj_in=obj_in)
