import psycopg
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.user_ban import UserBan
from app.realtime.hub import AfterCommit, hub, run_after_commit
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.friendship import friendship_repository
from app.repositories.user_ban import user_ban_repository
from app.schemas.events import UserBanCreated
from app.schemas.user_ban import UserBan as UserBanSchema
from app.schemas.user_ban import UserBanCreate
from app.services.friendship import announce_friendship_ended
from app.services.user import user_service


class UserBanService:
    async def ban_write_step(
        self, db: AsyncSession, *, banner_id: int, banned: User
    ) -> tuple[UserBan, AfterCommit]:
        banned_id = banned.id
        ban = await user_ban_repository.create(
            db, obj_in={"banner_id": banner_id, "banned": banned}
        )
        event = UserBanCreated(user_ban=UserBanSchema.model_validate(ban))
        chat_id: int | None = None
        if await friendship_repository.delete_pair(db, user_a=banner_id, user_b=banned_id):
            dialog = await dm_pair_repository.get(
                db, (min(banner_id, banned_id), max(banner_id, banned_id))
            )
            assert dialog is not None
            chat_id = dialog.chat_id

        async def after_commit() -> None:
            hub.publish(f"user:{banner_id}", event)
            if chat_id is not None:
                announce_friendship_ended(chat_id, banner_id, banned_id)

        return ban, after_commit

    async def ban(self, db: AsyncSession, *, banner: User, obj_in: UserBanCreate) -> UserBan:
        banned = await user_service.get_by_username(db, username=obj_in.username)
        banner_id, banned_id, username = banner.id, banned.id, banned.username
        await friendship_repository.lock_pair(db, user_a=banner_id, user_b=banned_id)
        try:
            ban, after_commit = await self.ban_write_step(db, banner_id=banner_id, banned=banned)
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            if (
                isinstance(exc.orig, psycopg.Error)
                and exc.orig.diag.constraint_name == "pk_user_bans"
            ):
                raise HTTPException(
                    status_code=409, detail=f"You have already banned {username}"
                ) from exc
            raise
        await run_after_commit(after_commit)
        return ban


user_ban_service = UserBanService()
