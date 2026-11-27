from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import token_digest
from app.models.user_session import UserSession
from app.realtime.hub import hub, run_after_commit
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
        session_id = session.id
        await user_session_repository.remove(db, id=session_id)
        await db.commit()

        async def after_commit() -> None:
            hub.close_session(session_id, 4401)

        await run_after_commit(after_commit)

    async def end_session(self, db: AsyncSession, *, session_id: int, user_id: int) -> None:
        session = await user_session_repository.get_for_user(
            db, session_id=session_id, user_id=user_id
        )
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
        await self.logout(db, session=session)


session_service = SessionService()
