from pydantic import BaseModel
from sqlalchemy import and_, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.user_ban import UserBan
from app.repositories.base import BaseRepository


class UserBanRepository(BaseRepository[UserBan, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(UserBan)

    async def exists_between(self, db: AsyncSession, *, user_a: int, user_b: int) -> bool:
        stmt = select(
            exists().where(
                or_(
                    and_(UserBan.banner_id == user_a, UserBan.banned_id == user_b),
                    and_(UserBan.banner_id == user_b, UserBan.banned_id == user_a),
                )
            )
        )
        return bool(await db.scalar(stmt))

    async def list_for_banner(self, db: AsyncSession, *, banner_id: int) -> list[UserBan]:
        stmt = (
            select(UserBan)
            .where(UserBan.banner_id == banner_id)
            .options(joinedload(UserBan.banned))
        )
        return list(await db.scalars(stmt))


user_ban_repository = UserBanRepository()
