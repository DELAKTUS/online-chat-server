from pydantic import BaseModel
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.room import Room
from app.repositories.base import BaseRepository


def _public_matching(q: str) -> list[ColumnElement[bool]]:
    conditions = [Room.visibility == "public"]
    if q:
        conditions.append(
            or_(
                Room.name.icontains(q, autoescape=True),
                Room.description.icontains(q, autoescape=True),
            )
        )
    return conditions


class RoomRepository(BaseRepository[Room, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Room)

    async def get_for_update(self, db: AsyncSession, *, chat_id: int) -> Room | None:
        stmt = (
            select(Room)
            .where(Room.chat_id == chat_id)
            .options(joinedload(Room.owner))
            .with_for_update(of=Room)
        )
        return await db.scalar(stmt)

    async def list_public(self, db: AsyncSession, *, q: str, skip: int, limit: int) -> list[Room]:
        stmt = (
            select(Room)
            .where(*_public_matching(q))
            .options(joinedload(Room.owner))
            .order_by(Room.name, Room.chat_id)
            .offset(skip)
            .limit(limit)
        )
        return list(await db.scalars(stmt))

    async def count_public(self, db: AsyncSession, *, q: str) -> int:
        stmt = select(func.count()).select_from(Room).where(*_public_matching(q))
        return await db.scalar(stmt) or 0


room_repository = RoomRepository()
