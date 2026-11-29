from functools import partial

import psycopg
from fastapi import HTTPException
from sqlalchemy import Row
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.chat_member import chat_member_repository
from app.repositories.friendship import friendship_repository
from app.repositories.room import room_repository
from app.repositories.room_invitation import room_invitation_repository
from app.repositories.user import user_repository
from app.schemas.events import DeletedUserRef, InvitationDeleted, UserDeleted
from app.schemas.member import MembershipCause
from app.schemas.room_invitation import InvitationRef
from app.schemas.user import AccountDelete, PasswordChange
from app.services.auth import auth_service, enforce_limit
from app.services.room import room_service
from app.services.xmpp_client import xmpp_client


class UserService:
    async def get_by_username(self, db: AsyncSession, *, username: str) -> User:
        user = await user_repository.get_by_username(db, username=username)
        if user is None:
            raise HTTPException(status_code=404, detail=f'No user named "{username}"')
        return user

    async def check_current_password(self, user: User, password: str) -> None:
        key = f"password|{user.id}"
        limiter = auth_service.password_check_limiter
        enforce_limit(limiter, key, "Too many password attempts")
        try:
            password_ok = await verify_password(password, user.password_hash)
        except HTTPException:
            limiter.refund(key)
            raise
        if not password_ok:
            raise HTTPException(status_code=403, detail="Current password is incorrect")
        limiter.clear(key)

    async def change_password(
        self, db: AsyncSession, *, user: User, obj_in: PasswordChange
    ) -> None:
        await self.check_current_password(user, obj_in.current_password)
        new_hash = await hash_password(obj_in.new_password)
        await user_repository.update(db, db_obj=user, obj_in={"password_hash": new_hash})
        await db.commit()

    async def delete_account(self, db: AsyncSession, *, user: User, obj_in: AccountDelete) -> None:
        await self.check_current_password(user, obj_in.current_password)
        user_id = user.id
        username = user.username
        for _ in range(3):
            try:
                locked = await room_repository.lock_owned(db, owner_id=user_id)
                await user_repository.lock(db, user_id=user_id)
                owned = await room_repository.owned_chat_ids(db, owner_id=user_id)
                if set(owned) != set(locked):
                    await db.rollback()
                    continue
                chats = await chat_member_repository.chat_ids_for_user(db, user_id=user_id)
                related = await friendship_repository.related_user_ids(db, user_id=user_id)
                cancelled = await room_invitation_repository.pending_from_inviter(
                    db, inviter_id=user_id
                )
                room_work = [
                    await room_service.delete_write_step(db, chat_id=chat_id) for chat_id in owned
                ]
                await user_repository.remove(db, id=user_id)
                await db.commit()
            except DBAPIError as exc:
                if not isinstance(exc.orig, psycopg.errors.DeadlockDetected):
                    raise
                await db.rollback()
                continue
            break
        else:
            raise HTTPException(
                status_code=409,
                detail="Account deletion conflicted with another change. Try again.",
            )

        async def close() -> None:
            hub.close_user(user_id, 4401)

        async def announce_deleted() -> None:
            topics = [f"chat:{chat_id}" for chat_id in chats] + [f"user:{id_}" for id_ in related]
            hub.publish_union(topics, UserDeleted(user=DeletedUserRef(id=user_id)))

        async def cancel_invitations() -> None:
            for invitee_id, chat_id in cancelled:
                hub.publish(
                    f"user:{invitee_id}",
                    InvitationDeleted(invitation=InvitationRef(chat_id=chat_id)),
                )

        await run_after_commit(close)
        for chat_id in chats:
            if chat_id not in owned:
                await run_after_commit(
                    partial(hub.revoke_membership, user_id, chat_id, MembershipCause.left)
                )
        await run_after_commit(announce_deleted)
        for work in room_work:
            await run_after_commit(work)
        await run_after_commit(cancel_invitations)
        await run_after_commit(lambda: xmpp_client.unregister(username))
        await run_after_commit(lambda: xmpp_client.remove_mam_for_user(username))

        async def drop_roster_items_pointing_here() -> None:
            suffix = f"@{xmpp_client.domain}"
            for owner, _ in await xmpp_client.list_roster_items(
                "any", contacts=f"{username}{suffix}"
            ):
                if owner.endswith(suffix):
                    await run_after_commit(
                        partial(
                            xmpp_client.delete_roster_item, owner.removesuffix(suffix), username
                        )
                    )

        await run_after_commit(drop_roster_items_pointing_here)

    async def owned_rooms(self, db: AsyncSession, *, user: User) -> list[Row[int, str, int]]:
        return await room_repository.owned_summary(db, owner_id=user.id)


user_service = UserService()
