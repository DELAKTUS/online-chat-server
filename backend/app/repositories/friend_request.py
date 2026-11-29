from pydantic import BaseModel
from sqlalchemy import Row, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.friend_request import FriendRequest
from app.repositories.base import BaseRepository

_LOADED = (joinedload(FriendRequest.sender), joinedload(FriendRequest.recipient))


class FriendRequestRepository(BaseRepository[FriendRequest, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(FriendRequest)

    async def list_for_user(self, db: AsyncSession, *, user_id: int) -> list[FriendRequest]:
        stmt = (
            select(FriendRequest)
            .where(or_(FriendRequest.sender_id == user_id, FriendRequest.recipient_id == user_id))
            .options(*_LOADED)
        )
        return list(await db.scalars(stmt))

    async def get_pair(self, db: AsyncSession, *, user_a: int, user_b: int) -> FriendRequest | None:
        stmt = select(FriendRequest).where(
            FriendRequest.user_low == min(user_a, user_b),
            FriendRequest.user_high == max(user_a, user_b),
        )
        return await db.scalar(stmt)

    async def get_loaded(self, db: AsyncSession, *, request_id: int) -> FriendRequest | None:
        stmt = select(FriendRequest).where(FriendRequest.id == request_id).options(*_LOADED)
        return await db.scalar(stmt)

    async def claim(self, db: AsyncSession, *, request_id: int, recipient_id: int) -> int | None:
        stmt = (
            delete(FriendRequest)
            .where(FriendRequest.id == request_id, FriendRequest.recipient_id == recipient_id)
            .returning(FriendRequest.id)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def delete_for_participant(
        self, db: AsyncSession, *, request_id: int, user_id: int
    ) -> Row | None:
        stmt = (
            delete(FriendRequest)
            .where(
                FriendRequest.id == request_id,
                or_(FriendRequest.sender_id == user_id, FriendRequest.recipient_id == user_id),
            )
            .returning(FriendRequest.id, FriendRequest.sender_id, FriendRequest.recipient_id)
        )
        return (await db.execute(stmt)).one_or_none()

    async def delete_pair(self, db: AsyncSession, *, user_a: int, user_b: int) -> int | None:
        stmt = (
            delete(FriendRequest)
            .where(
                FriendRequest.user_low == min(user_a, user_b),
                FriendRequest.user_high == max(user_a, user_b),
            )
            .returning(FriendRequest.id)
        )
        return (await db.execute(stmt)).scalar_one_or_none()


friend_request_repository = FriendRequestRepository()
