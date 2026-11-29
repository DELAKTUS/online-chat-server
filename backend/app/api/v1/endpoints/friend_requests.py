from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.friend_request import FriendRequest as FriendRequestSchema
from app.schemas.friend_request import FriendRequestCreate
from app.services.friend_request import friend_request_service

router = APIRouter()


@router.get("/", response_model=list[FriendRequestSchema])
async def list_friend_requests(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await friend_request_service.list_for_user(db, user=user)


@router.post("/", response_model=FriendRequestSchema, status_code=201)
async def send_friend_request(
    obj_in: FriendRequestCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    if obj_in.username == user.username:
        raise HTTPException(status_code=422, detail="You cannot add yourself")
    return await friend_request_service.send(db, sender=user, obj_in=obj_in)


@router.post("/{request_id}/accept", status_code=204, response_model=None)
async def accept_friend_request(
    request_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await friend_request_service.accept(db, request_id=request_id, user=user)


@router.delete("/{request_id}", status_code=204, response_model=None)
async def delete_friend_request(
    request_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await friend_request_service.delete(db, request_id=request_id, user=user)
