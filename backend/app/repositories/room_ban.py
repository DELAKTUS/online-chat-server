from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.room_ban import RoomBan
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


room_ban_repository = RoomBanRepository()
