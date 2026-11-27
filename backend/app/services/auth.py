from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.user import User
from app.repositories.user import user_repository
from app.schemas.user import UserCreate


class AuthService:
    async def register(self, db: AsyncSession, *, obj_in: UserCreate) -> User:
        hashed = await hash_password(obj_in.password)
        try:
            user = await user_repository.create(
                db,
                obj_in={
                    "email": obj_in.email,
                    "username": obj_in.username,
                    "password_hash": hashed,
                },
            )
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(status_code=409, detail="Email or username already taken") from exc
        return user


auth_service = AuthService()
