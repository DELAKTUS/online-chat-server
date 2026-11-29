from typing import Any

from pydantic import BaseModel
from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.username import RegisteredUsername
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(User)

    async def create(self, db: AsyncSession, *, obj_in: BaseModel | dict[str, Any]) -> User:
        data = obj_in if isinstance(obj_in, dict) else obj_in.model_dump()
        await db.execute(insert(RegisteredUsername).values(username=data["username"]))
        return await super().create(db, obj_in=data)

    async def get_by_email(self, db: AsyncSession, *, email: str) -> User | None:
        return await db.scalar(select(User).where(User.email == email))

    async def get_by_username(self, db: AsyncSession, *, username: str) -> User | None:
        return await db.scalar(select(User).where(User.username == username))

    async def lock(self, db: AsyncSession, *, user_id: int) -> None:
        await db.execute(select(User.id).where(User.id == user_id).with_for_update())


user_repository = UserRepository()
