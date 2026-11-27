from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.room import Room as RoomSchema
from app.schemas.room import RoomCreate
from app.services.room import room_service

router = APIRouter()


@router.post("/", response_model=RoomSchema, status_code=201)
async def create_room(
    obj_in: RoomCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_service.create_room(db, obj_in=obj_in, user=user)
