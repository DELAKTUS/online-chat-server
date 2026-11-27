from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.user_session import UserSession
from app.repositories.base import BaseRepository


class UserSessionRepository(BaseRepository[UserSession, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(UserSession)

    async def get_active_by_token_hash(
        self, db: AsyncSession, *, token_hash: str
    ) -> UserSession | None:
        stmt = (
            select(UserSession)
            .where(UserSession.token_hash == token_hash, UserSession.expires_at > func.now())
            .options(joinedload(UserSession.user))
        )
        return await db.scalar(stmt)

    async def get_for_user(
        self, db: AsyncSession, *, session_id: int, user_id: int
    ) -> UserSession | None:
        stmt = select(UserSession).where(
            UserSession.id == session_id, UserSession.user_id == user_id
        )
        return await db.scalar(stmt)

    async def list_active_by_user(
        self, db: AsyncSession, *, user_id: int, skip: int = 0, limit: int = 100
    ) -> list[UserSession]:
        stmt = (
            select(UserSession)
            .where(UserSession.user_id == user_id, UserSession.expires_at > func.now())
            .order_by(UserSession.created_at.desc(), UserSession.id.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(await db.scalars(stmt))

    async def count_active_by_user(self, db: AsyncSession, *, user_id: int) -> int:
        stmt = (
            select(func.count())
            .select_from(UserSession)
            .where(UserSession.user_id == user_id, UserSession.expires_at > func.now())
        )
        return await db.scalar(stmt) or 0

    async def delete_expired_by_user(self, db: AsyncSession, *, user_id: int) -> None:
        await db.execute(
            delete(UserSession).where(
                UserSession.user_id == user_id, UserSession.expires_at <= func.now()
            )
        )

    async def delete_by_user(self, db: AsyncSession, *, user_id: int) -> None:
        await db.execute(delete(UserSession).where(UserSession.user_id == user_id))


user_session_repository = UserSessionRepository()
