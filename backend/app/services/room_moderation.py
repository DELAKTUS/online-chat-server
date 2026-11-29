from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.chat_member import ChatMember
from app.models.room import Room
from app.models.room_ban import RoomBan
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.user import user_repository
from app.schemas.events import MemberUpdated
from app.schemas.member import Member, MemberRole, MembershipCause
from app.services.xmpp_client import xmpp_client


class RoomModerationService:
    async def _locked_target(
        self, db: AsyncSession, *, chat_id: int, target_id: int, actor: User
    ) -> tuple[Room, str, ChatMember]:
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if not await policy.is_room_admin(db, chat_id=chat_id, user_id=actor.id):
            raise HTTPException(status_code=403, detail="Only room admins can do this")
        target = await user_repository.get(db, target_id)
        if target is None:
            raise HTTPException(status_code=404, detail="User not found")
        username = target.username
        membership = await chat_member_repository.get(db, (chat_id, target_id))
        if membership is None:
            raise HTTPException(status_code=404, detail=f"{username} is not a member of this room")
        return room, username, membership

    async def list_bans(
        self, db: AsyncSession, *, chat_id: int, skip: int, limit: int, actor: User
    ) -> tuple[list[RoomBan], int]:
        if await room_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if not await policy.is_room_admin(db, chat_id=chat_id, user_id=actor.id):
            raise HTTPException(status_code=403, detail="Only room admins can do this")
        bans = await room_ban_repository.list_by_room(db, chat_id=chat_id, skip=skip, limit=limit)
        return bans, await room_ban_repository.count_by_room(db, chat_id=chat_id)

    async def unban(self, db: AsyncSession, *, chat_id: int, target_id: int, actor: User) -> None:
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if not await policy.is_room_admin(db, chat_id=chat_id, user_id=actor.id):
            raise HTTPException(status_code=403, detail="Only room admins can do this")
        if await room_ban_repository.remove(db, id=(chat_id, target_id)) is None:
            raise HTTPException(status_code=404, detail="This user is not banned from this room")
        target = await user_repository.get(db, target_id)
        assert target is not None
        username = target.username
        public = room.visibility == "public"
        await db.commit()
        if public:
            await run_after_commit(lambda: xmpp_client.set_affiliation(chat_id, username, "none"))

    async def remove_member(
        self,
        db: AsyncSession,
        *,
        chat_id: int,
        target_id: int,
        cause: MembershipCause,
        actor: User,
    ) -> None:
        room, username, membership = await self._locked_target(
            db, chat_id=chat_id, target_id=target_id, actor=actor
        )
        refusal = policy.removal_refusal(
            room=room, actor_id=actor.id, target_id=target_id, target_role=membership.role
        )
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        await chat_member_repository.remove(db, id=(chat_id, target_id))
        await room_ban_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": target_id, "banned_by": actor.id}
        )
        public = room.visibility == "public"
        await db.commit()
        await run_after_commit(lambda: hub.revoke_membership(target_id, chat_id, cause))
        if public:
            await run_after_commit(
                lambda: xmpp_client.set_affiliation(chat_id, username, "outcast")
            )

    async def change_role(
        self, db: AsyncSession, *, chat_id: int, target_id: int, role: MemberRole, actor: User
    ) -> Member:
        room, username, membership = await self._locked_target(
            db, chat_id=chat_id, target_id=target_id, actor=actor
        )
        if role == MemberRole.admin:
            if membership.role == MemberRole.admin:
                raise HTTPException(status_code=409, detail=f"{username} is already an admin")
        else:
            refusal = policy.demotion_refusal(room=room, actor_id=actor.id, target_id=target_id)
            if refusal:
                raise HTTPException(status_code=403, detail=refusal)
            if membership.role != MemberRole.admin:
                raise HTTPException(status_code=409, detail=f"{username} is not an admin")
        await chat_member_repository.update(db, db_obj=membership, obj_in={"role": role.value})
        member = Member(
            chat_id=chat_id,
            user_id=target_id,
            username=username,
            role=role,
            joined_at=membership.joined_at,
        )
        await db.commit()

        async def publish() -> None:
            hub.publish(f"chat:{chat_id}", MemberUpdated(member=member))

        await run_after_commit(publish)
        return member


room_moderation_service = RoomModerationService()
