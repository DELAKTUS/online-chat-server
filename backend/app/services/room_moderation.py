from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.user import user_repository
from app.schemas.member import MembershipCause


class RoomModerationService:
    async def remove_member(
        self,
        db: AsyncSession,
        *,
        chat_id: int,
        target_id: int,
        cause: MembershipCause,
        actor: User,
    ) -> None:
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
        refusal = policy.removal_refusal(
            room=room, actor_id=actor.id, target_id=target_id, target_role=membership.role
        )
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        await chat_member_repository.remove(db, id=(chat_id, target_id))
        await room_ban_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": target_id, "banned_by": actor.id}
        )
        await db.commit()
        await run_after_commit(lambda: hub.revoke_membership(target_id, chat_id, cause))


room_moderation_service = RoomModerationService()
