from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.member import Member, MembershipCause, RoleUpdate
from app.schemas.pagination import PaginatedResponse
from app.schemas.room import CatalogRoom, RoomCreate, RoomUpdate
from app.schemas.room import Room as RoomSchema
from app.schemas.room_ban import RoomBan as RoomBanSchema
from app.schemas.room_invitation import Invitation as InvitationSchema
from app.schemas.room_invitation import InvitationCreate
from app.services.room import room_service
from app.services.room_invitation import room_invitation_service
from app.services.room_moderation import room_moderation_service

router = APIRouter()


@router.post("/", response_model=RoomSchema, status_code=201)
async def create_room(
    obj_in: RoomCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_service.create_room(db, obj_in=obj_in, user=user)


@router.put("/{chat_id}", response_model=RoomSchema)
async def update_room(
    chat_id: RowId,
    obj_in: RoomUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_service.update_settings(db, chat_id=chat_id, obj_in=obj_in, user=user)


@router.delete("/{chat_id}", status_code=204, response_model=None)
async def delete_room(
    chat_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await room_service.delete_room(db, chat_id=chat_id, user=user)


@router.post("/{chat_id}/join", response_model=RoomSchema, status_code=201)
async def join_room(
    chat_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_service.join_room(db, chat_id=chat_id, user=user)


@router.post("/{chat_id}/leave", status_code=204, response_model=None)
async def leave_room(
    chat_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await room_service.leave_room(db, chat_id=chat_id, user=user)


@router.delete("/{chat_id}/members/{user_id}", status_code=204, response_model=None)
async def remove_member(
    chat_id: RowId,
    user_id: RowId,
    cause: Literal[MembershipCause.removed, MembershipCause.banned] = Query(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await room_moderation_service.remove_member(
        db, chat_id=chat_id, target_id=user_id, cause=cause, actor=user
    )


@router.patch("/{chat_id}/members/{user_id}", response_model=Member)
async def change_role(
    chat_id: RowId,
    user_id: RowId,
    obj_in: RoleUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_moderation_service.change_role(
        db, chat_id=chat_id, target_id=user_id, role=obj_in.role, actor=user
    )


@router.get("/{chat_id}/bans", response_model=PaginatedResponse[RoomBanSchema])
async def list_bans(
    chat_id: RowId,
    skip: int = Query(0, ge=0, le=2147483647),
    limit: int = Query(100, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    items, total = await room_moderation_service.list_bans(
        db, chat_id=chat_id, skip=skip, limit=limit, actor=user
    )
    pages = (total + limit - 1) // limit if total else 1
    return PaginatedResponse(
        items=items, total=total, page=skip // limit + 1, size=len(items), pages=pages
    )


@router.delete("/{chat_id}/bans/{user_id}", status_code=204, response_model=None)
async def unban(
    chat_id: RowId,
    user_id: RowId,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    await room_moderation_service.unban(db, chat_id=chat_id, target_id=user_id, actor=user)


@router.post("/{chat_id}/invitations", response_model=InvitationSchema, status_code=201)
async def invite(
    chat_id: RowId,
    obj_in: InvitationCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_invitation_service.invite(db, chat_id=chat_id, obj_in=obj_in, inviter=user)


@router.get("/", response_model=PaginatedResponse[CatalogRoom])
async def list_catalog(
    q: str = Query("", max_length=100),
    skip: int = Query(0, ge=0, le=2147483647),
    limit: int = Query(100, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    items, total = await room_service.list_catalog(
        db, q=q.strip(), skip=skip, limit=limit, user=user
    )
    pages = (total + limit - 1) // limit if total else 1
    return PaginatedResponse(
        items=items, total=total, page=skip // limit + 1, size=len(items), pages=pages
    )
