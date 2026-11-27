from pydantic import BaseModel
from sqlalchemy import delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.password_reset import PasswordReset
from app.repositories.base import BaseRepository


class PasswordResetRepository(BaseRepository[PasswordReset, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(PasswordReset)

    async def consume(self, db: AsyncSession, *, token_hash: str) -> int | None:
        stmt = (
            delete(PasswordReset)
            .where(PasswordReset.token_hash == token_hash, PasswordReset.expires_at > func.now())
            .returning(PasswordReset.user_id)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def delete_by_user(self, db: AsyncSession, *, user_id: int) -> None:
        await db.execute(delete(PasswordReset).where(PasswordReset.user_id == user_id))


password_reset_repository = PasswordResetRepository()
