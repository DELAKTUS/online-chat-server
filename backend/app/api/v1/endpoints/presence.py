from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.presence import UserPresence
from app.services.presence import presence_service

router = APIRouter()


@router.get("/", response_model=list[UserPresence])
async def get_presence(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await presence_service.snapshot(db, user=user)
