from pydantic import BaseModel
from sqlalchemy import func, select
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


user_session_repository = UserSessionRepository()
