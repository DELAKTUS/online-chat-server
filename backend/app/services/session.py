from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import token_digest
from app.models.user_session import UserSession
from app.repositories.user_session import user_session_repository


class SessionService:
    async def resolve(self, db: AsyncSession, *, token: str) -> UserSession | None:
        return await user_session_repository.get_active_by_token_hash(
            db, token_hash=token_digest(token)
        )

    async def list_for_user(
        self, db: AsyncSession, *, user_id: int, skip: int, limit: int
    ) -> tuple[list[UserSession], int]:
        items = await user_session_repository.list_active_by_user(
            db, user_id=user_id, skip=skip, limit=limit
        )
        total = await user_session_repository.count_active_by_user(db, user_id=user_id)
        return items, total

    async def logout(self, db: AsyncSession, *, session: UserSession) -> None:
        await user_session_repository.remove(db, id=session.id)
        await db.commit()


session_service = SessionService()
