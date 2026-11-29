from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.room_ban import RoomBan
from app.models.user import User
from app.repositories.base import BaseRepository


class RoomBanRepository(BaseRepository[RoomBan, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(RoomBan)

    async def banned_chat_ids(
        self, db: AsyncSession, *, user_id: int, chat_ids: list[int]
    ) -> set[int]:
        stmt = select(RoomBan.chat_id).where(
            RoomBan.user_id == user_id, RoomBan.chat_id.in_(chat_ids)
        )
        return set(await db.scalars(stmt))

    async def banned_usernames_by_room(
        self, db: AsyncSession, *, chat_ids: list[int]
    ) -> dict[int, set[str]]:
        stmt = (
            select(RoomBan.chat_id, User.username)
            .join(User, User.id == RoomBan.user_id)
            .where(RoomBan.chat_id.in_(chat_ids))
        )
        banned: dict[int, set[str]] = {}
        for chat_id, username in await db.execute(stmt):
            banned.setdefault(chat_id, set()).add(username)
        return banned

    async def list_by_room(
        self, db: AsyncSession, *, chat_id: int, skip: int, limit: int
    ) -> list[RoomBan]:
        stmt = (
            select(RoomBan)
            .where(RoomBan.chat_id == chat_id)
            .options(joinedload(RoomBan.user), joinedload(RoomBan.banned_by_user))
            .order_by(RoomBan.created_at, RoomBan.user_id)
            .offset(skip)
            .limit(limit)
        )
        return list(await db.scalars(stmt))

    async def count_by_room(self, db: AsyncSession, *, chat_id: int) -> int:
        stmt = select(func.count()).select_from(RoomBan).where(RoomBan.chat_id == chat_id)
        return await db.scalar(stmt) or 0


room_ban_repository = RoomBanRepository()
