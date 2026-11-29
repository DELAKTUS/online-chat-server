import psycopg
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.user_ban import UserBan
from app.realtime.hub import AfterCommit, hub, run_after_commit
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.friend_request import friend_request_repository
from app.repositories.friendship import friendship_repository
from app.repositories.room_invitation import room_invitation_repository
from app.repositories.user import user_repository
from app.repositories.user_ban import user_ban_repository
from app.schemas.events import UserBanCreated, UserBanDeleted
from app.schemas.user_ban import UserBan as UserBanSchema
from app.schemas.user_ban import UserBanCreate, UserBanRef
from app.services.friend_request import publish_request_deleted
from app.services.friendship import announce_friendship_ended
from app.services.room_invitation import publish_deleted
from app.services.user import user_service
from app.services.xmpp_client import xmpp_client


class UserBanService:
    async def ban_write_step(
        self, db: AsyncSession, *, banner_id: int, banned: User
    ) -> tuple[UserBan, AfterCommit]:
        banned_id, banned_name = banned.id, banned.username
        banner = await user_repository.get(db, banner_id)
        assert banner is not None
        banner_name = banner.username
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
        request_id = await friend_request_repository.delete_pair(
            db, user_a=banner_id, user_b=banned_id
        )
        invitation_chat_ids = await room_invitation_repository.delete_from_inviter(
            db, inviter_id=banned_id, invitee_id=banner_id
        )

        async def after_commit() -> None:
            hub.publish(f"user:{banner_id}", event)
            if chat_id is not None:
                await announce_friendship_ended(chat_id, banner_id, banned_id)
            if request_id is not None:
                publish_request_deleted(request_id, banner_id, banned_id)
            for invitation_chat_id in invitation_chat_ids:
                publish_deleted(banner_id, invitation_chat_id)
            await run_after_commit(lambda: xmpp_client.delete_roster_item(banner_name, banned_name))
            await run_after_commit(lambda: xmpp_client.delete_roster_item(banned_name, banner_name))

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
            if isinstance(exc.orig, psycopg.errors.ForeignKeyViolation):
                raise HTTPException(status_code=404, detail=f'No user named "{username}"') from None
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

    async def list_for_user(self, db: AsyncSession, *, user: User) -> list[UserBan]:
        return await user_ban_repository.list_for_banner(db, banner_id=user.id)

    async def unban(self, db: AsyncSession, *, banner: User, banned_id: int) -> None:
        banner_id = banner.id
        if await user_ban_repository.remove(db, id=(banner_id, banned_id)) is None:
            raise HTTPException(status_code=404, detail="This user is not banned")
        await db.commit()
        event = UserBanDeleted(user_ban=UserBanRef(banned_id=banned_id))

        async def after_commit() -> None:
            hub.publish(f"user:{banner_id}", event)

        await run_after_commit(after_commit)


user_ban_service = UserBanService()
