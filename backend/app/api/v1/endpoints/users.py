from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.user import PasswordChange
from app.schemas.user import User as UserSchema
from app.services.user import user_service

router = APIRouter()


@router.get("/me", response_model=UserSchema)
async def read_me(user: User = Depends(current_user)):
    return user


@router.post("/me/password", status_code=204, response_model=None)
async def change_password(
    obj_in: PasswordChange,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await user_service.change_password(db, user=user, obj_in=obj_in)
