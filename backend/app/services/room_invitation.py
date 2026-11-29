import psycopg
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.room import Room
from app.models.room_invitation import RoomInvitation
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_invitation import room_invitation_repository
from app.schemas.events import InvitationCreated, InvitationDeleted
from app.schemas.room_invitation import Invitation as InvitationSchema
from app.schemas.room_invitation import InvitationCreate, InvitationRef
from app.services.room import room_service
from app.services.user import user_service

INVITATION_GONE = "This invitation no longer exists"


def publish_deleted(user_id: int, chat_id: int) -> None:
    hub.publish(f"user:{user_id}", InvitationDeleted(invitation=InvitationRef(chat_id=chat_id)))


class RoomInvitationService:
    async def invite(
        self, db: AsyncSession, *, chat_id: int, obj_in: InvitationCreate, inviter: User
    ) -> RoomInvitation:
        inviter_id = inviter.id
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        refusal = await policy.invite_refusal(db, room=room, inviter_id=inviter_id)
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        invitee = await user_service.get_by_username(db, username=obj_in.username)
        invitee_id = invitee.id
        username = invitee.username
        if invitee_id == inviter_id:
            raise HTTPException(status_code=409, detail="You are already a member")
        if await policy.has_banned(db, banner_id=invitee_id, banned_id=inviter_id):
            raise HTTPException(status_code=403, detail="You cannot invite this user")
        if await chat_member_repository.exists(db, chat_id=chat_id, user_id=invitee_id):
            raise HTTPException(status_code=409, detail=f"{username} is already a member")
        if await policy.banned_room_ids(db, user_id=invitee_id, chat_ids=[chat_id]):
            raise HTTPException(status_code=403, detail=f"{username} is banned from this room")
        try:
            await room_invitation_repository.create(
                db,
                obj_in={"chat_id": chat_id, "invitee_id": invitee_id, "inviter_id": inviter_id},
            )
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            if isinstance(exc.orig, psycopg.errors.ForeignKeyViolation):
                raise HTTPException(status_code=404, detail=f'No user named "{username}"') from None
            if (
                isinstance(exc.orig, psycopg.Error)
                and exc.orig.diag.constraint_name == "pk_room_invitations"
            ):
                raise HTTPException(
                    status_code=409, detail=f"{username} already has a pending invitation"
                ) from exc
            raise

        loaded = await room_invitation_repository.get_loaded(
            db, chat_id=chat_id, invitee_id=invitee_id
        )
        assert loaded is not None

        async def publish() -> None:
            hub.publish(
                f"user:{invitee_id}",
                InvitationCreated(invitation=InvitationSchema.model_validate(loaded)),
            )

        await run_after_commit(publish)
        return loaded

    async def accept(self, db: AsyncSession, *, chat_id: int, user: User) -> Room:
        user_id = user.id
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        invitation = await room_invitation_repository.get(db, (chat_id, user_id))
        if room is None or invitation is None:
            raise HTTPException(status_code=404, detail=INVITATION_GONE)
        if await policy.has_banned(db, banner_id=user_id, banned_id=invitation.inviter_id):
            raise HTTPException(status_code=403, detail="You cannot accept this invitation")
        refusal = await policy.room_ban_refusal(db, chat_id=chat_id, user_id=user_id)
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        try:
            join_work = await room_service.join_write_step(db, chat_id=chat_id, user=user)
            await room_invitation_repository.remove(db, id=(chat_id, user_id))
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            if (
                isinstance(exc.orig, psycopg.Error)
                and exc.orig.diag.constraint_name == "pk_chat_members"
            ):
                raise HTTPException(
                    status_code=409, detail="You are already a member of this room"
                ) from exc
            raise

        async def after_commit() -> None:
            await join_work()
            publish_deleted(user_id, chat_id)

        await run_after_commit(after_commit)
        return room

    async def decline(self, db: AsyncSession, *, chat_id: int, user: User) -> None:
        user_id = user.id
        if await room_invitation_repository.remove(db, id=(chat_id, user_id)) is None:
            raise HTTPException(status_code=404, detail=INVITATION_GONE)
        await db.commit()

        async def after_commit() -> None:
            publish_deleted(user_id, chat_id)

        await run_after_commit(after_commit)

    async def list_for_user(self, db: AsyncSession, *, user: User) -> list[RoomInvitation]:
        return await room_invitation_repository.list_for_invitee(db, invitee_id=user.id)


room_invitation_service = RoomInvitationService()
