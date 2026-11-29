from pydantic import BaseModel
from sqlalchemy import ColumnElement, and_, delete, exists, func, literal, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.models.friendship import Friendship
from app.models.user_ban import UserBan
from app.repositories.base import BaseRepository


def messaging_allowed_clause(
    user_a: ColumnElement[int] | InstrumentedAttribute[int],
    user_b: ColumnElement[int] | InstrumentedAttribute[int],
) -> ColumnElement[bool]:
    friends = exists().where(
        Friendship.user_low == func.least(user_a, user_b),
        Friendship.user_high == func.greatest(user_a, user_b),
    )
    banned = exists().where(
        or_(
            and_(UserBan.banner_id == user_a, UserBan.banned_id == user_b),
            and_(UserBan.banner_id == user_b, UserBan.banned_id == user_a),
        )
    )
    return and_(friends, ~banned)


class FriendshipRepository(BaseRepository[Friendship, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Friendship)

    async def lock_pair(self, db: AsyncSession, *, user_a: int, user_b: int) -> None:
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:low, :high)"),
            {"low": min(user_a, user_b), "high": max(user_a, user_b)},
        )

    async def exists_pair(self, db: AsyncSession, *, user_a: int, user_b: int) -> bool:
        stmt = select(
            exists().where(
                Friendship.user_low == min(user_a, user_b),
                Friendship.user_high == max(user_a, user_b),
            )
        )
        return bool(await db.scalar(stmt))

    async def delete_pair(self, db: AsyncSession, *, user_a: int, user_b: int) -> bool:
        stmt = (
            delete(Friendship)
            .where(
                Friendship.user_low == min(user_a, user_b),
                Friendship.user_high == max(user_a, user_b),
            )
            .returning(Friendship.user_low)
        )
        return (await db.execute(stmt)).first() is not None

    async def messaging_allowed(self, db: AsyncSession, *, user_a: int, user_b: int) -> bool:
        stmt = select(messaging_allowed_clause(literal(user_a), literal(user_b)))
        return bool(await db.scalar(stmt))


friendship_repository = FriendshipRepository()
