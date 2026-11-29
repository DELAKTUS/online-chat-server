from pydantic import BaseModel
from sqlalchemy import ColumnElement, Row, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.chat import Chat
from app.models.chat_member import ChatMember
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

    async def get_by_name(self, db: AsyncSession, *, name: str) -> Room | None:
        stmt = select(Room).where(Room.name == name).options(joinedload(Room.owner))
        return await db.scalar(stmt)

    async def lock_owned(self, db: AsyncSession, *, owner_id: int) -> list[int]:
        stmt = (
            select(Room.chat_id)
            .join(Chat, Chat.id == Room.chat_id)
            .where(Room.owner_id == owner_id)
            .order_by(Room.chat_id)
            .with_for_update(of=[Room, Chat])
        )
        return list(await db.scalars(stmt))

    async def owned_chat_ids(self, db: AsyncSession, *, owner_id: int) -> list[int]:
        return list(await db.scalars(select(Room.chat_id).where(Room.owner_id == owner_id)))

    async def owned_summary(
        self, db: AsyncSession, *, owner_id: int
    ) -> list[Row[tuple[int, str, int]]]:
        stmt = (
            select(Room.chat_id, Room.name, func.count(ChatMember.user_id).label("member_count"))
            .join(ChatMember, ChatMember.chat_id == Room.chat_id)
            .where(Room.owner_id == owner_id)
            .group_by(Room.chat_id, Room.name)
        )
        return list(await db.execute(stmt))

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
