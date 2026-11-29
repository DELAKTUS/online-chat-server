from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_user
from app.db.base import get_db
from app.models.user import User
from app.services.friendship import friendship_service

router = APIRouter()


@router.delete("/{user_id}", status_code=204, response_model=None)
async def remove_friend(
    user_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await friendship_service.remove(db, user=user, friend_id=user_id)
