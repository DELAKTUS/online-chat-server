from pydantic import BaseModel
from sqlalchemy import ColumnElement, and_, delete, exists, func, literal, or_, select, text, union
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, aliased

from app.models.friend_request import FriendRequest
from app.models.friendship import Friendship
from app.models.user import User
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

    async def related_user_ids(self, db: AsyncSession, *, user_id: int) -> list[int]:
        stmt = union(
            select(Friendship.user_high).where(Friendship.user_low == user_id),
            select(Friendship.user_low).where(Friendship.user_high == user_id),
            select(FriendRequest.recipient_id).where(FriendRequest.sender_id == user_id),
            select(FriendRequest.sender_id).where(FriendRequest.recipient_id == user_id),
            select(UserBan.banned_id).where(UserBan.banner_id == user_id),
            select(UserBan.banner_id).where(UserBan.banned_id == user_id),
        )
        return list(await db.scalars(stmt))

    async def messaging_allowed(self, db: AsyncSession, *, user_a: int, user_b: int) -> bool:
        stmt = select(messaging_allowed_clause(literal(user_a), literal(user_b)))
        return bool(await db.scalar(stmt))

    async def messaging_username_pairs(self, db: AsyncSession) -> list[tuple[str, str]]:
        low, high = aliased(User), aliased(User)
        stmt = (
            select(low.username, high.username)
            .select_from(Friendship)
            .join(low, low.id == Friendship.user_low)
            .join(high, high.id == Friendship.user_high)
            .where(messaging_allowed_clause(Friendship.user_low, Friendship.user_high))
        )
        return [(low_name, high_name) for low_name, high_name in await db.execute(stmt)]


friendship_repository = FriendshipRepository()
