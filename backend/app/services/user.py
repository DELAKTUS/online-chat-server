from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.repositories.user import user_repository
from app.schemas.user import PasswordChange


class UserService:
    async def change_password(
        self, db: AsyncSession, *, user: User, obj_in: PasswordChange
    ) -> None:
        if not await verify_password(obj_in.current_password, user.password_hash):
            raise HTTPException(status_code=403, detail="Current password is incorrect")
        new_hash = await hash_password(obj_in.new_password)
        await user_repository.update(db, db_obj=user, obj_in={"password_hash": new_hash})
        await db.commit()


user_service = UserService()
