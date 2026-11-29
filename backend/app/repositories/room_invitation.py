from pydantic import BaseModel
from sqlalchemy import Row, delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.room import Room
from app.models.room_invitation import RoomInvitation
from app.repositories.base import BaseRepository

_LOADED = (
    joinedload(RoomInvitation.room).joinedload(Room.owner),
    joinedload(RoomInvitation.inviter),
)


class RoomInvitationRepository(BaseRepository[RoomInvitation, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(RoomInvitation)

    async def get_loaded(
        self, db: AsyncSession, *, chat_id: int, invitee_id: int
    ) -> RoomInvitation | None:
        stmt = (
            select(RoomInvitation)
            .where(RoomInvitation.chat_id == chat_id, RoomInvitation.invitee_id == invitee_id)
            .options(*_LOADED)
        )
        return await db.scalar(stmt)

    async def list_for_invitee(self, db: AsyncSession, *, invitee_id: int) -> list[RoomInvitation]:
        stmt = (
            select(RoomInvitation).where(RoomInvitation.invitee_id == invitee_id).options(*_LOADED)
        )
        return list(await db.scalars(stmt))

    async def pending_from_inviter(
        self, db: AsyncSession, *, inviter_id: int
    ) -> list[Row[int, int]]:
        stmt = (
            select(RoomInvitation.invitee_id, RoomInvitation.chat_id)
            .join(Room, Room.chat_id == RoomInvitation.chat_id)
            .where(RoomInvitation.inviter_id == inviter_id, Room.owner_id != inviter_id)
        )
        return list((await db.execute(stmt)).all())

    async def delete_for_room(self, db: AsyncSession, *, chat_id: int) -> list[int]:
        stmt = (
            delete(RoomInvitation)
            .where(RoomInvitation.chat_id == chat_id)
            .returning(RoomInvitation.invitee_id)
        )
        return list(await db.scalars(stmt))

    async def delete_from_inviter(
        self, db: AsyncSession, *, inviter_id: int, invitee_id: int
    ) -> list[int]:
        stmt = (
            delete(RoomInvitation)
            .where(RoomInvitation.inviter_id == inviter_id, RoomInvitation.invitee_id == invitee_id)
            .returning(RoomInvitation.chat_id)
        )
        return list(await db.scalars(stmt))


room_invitation_repository = RoomInvitationRepository()
