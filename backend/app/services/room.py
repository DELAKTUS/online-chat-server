import asyncio
import logging
from functools import partial

import psycopg
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.core.config import settings
from app.models.room import Room
from app.models.user import User
from app.realtime.hub import AfterCommit, hub, run_after_commit
from app.realtime.presence import presence
from app.repositories.attachment import attachment_repository
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.room_invitation import room_invitation_repository
from app.schemas.events import (
    InvitationDeleted,
    MemberJoined,
    PresenceChanged,
    RoomUpdated,
)
from app.schemas.member import Member, MemberRole, MembershipCause
from app.schemas.presence import UserPresence
from app.schemas.room import CatalogRoom, RoomCreate, RoomUpdate, RoomVisibility
from app.schemas.room import Room as RoomSchema
from app.schemas.room_invitation import InvitationRef
from app.services.xmpp_client import xmpp_client

logger = logging.getLogger(__name__)


class RoomService:
    async def create_write_step(
        self, db: AsyncSession, *, obj_in: RoomCreate, user: User
    ) -> tuple[Room, AfterCommit]:
        chat = await chat_repository.create(db, obj_in={"kind": "room"})
        chat_id = chat.id
        membership = await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": user.id, "role": "admin"}
        )
        room = await room_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "name": obj_in.name,
                "description": obj_in.description,
                "visibility": obj_in.visibility.value,
                "owner": user,
            },
        )
        member = Member(
            chat_id=chat_id,
            user_id=user.id,
            username=user.username,
            role=MemberRole.owner,
            joined_at=membership.joined_at,
        )
        public = obj_in.visibility is RoomVisibility.public
        name, description = obj_in.name, obj_in.description

        async def after_commit() -> None:
            topic = f"chat:{chat_id}"
            hub.subscribe_user(member.user_id, topic)
            hub.publish(topic, MemberJoined(member=member))
            if public:
                await run_after_commit(
                    lambda: xmpp_client.create_room(chat_id, title=name, description=description)
                )

        return room, after_commit

    async def create_room(self, db: AsyncSession, *, obj_in: RoomCreate, user: User) -> Room:
        try:
            room, after_commit = await self.create_write_step(db, obj_in=obj_in, user=user)
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            if (
                isinstance(exc.orig, psycopg.Error)
                and exc.orig.diag.constraint_name == "uq_rooms_name"
            ):
                raise HTTPException(status_code=409, detail="This room name is taken") from exc
            raise
        await run_after_commit(after_commit)
        return room

    async def join_write_step(self, db: AsyncSession, *, chat_id: int, user: User) -> AfterCommit:
        membership = await chat_member_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "user_id": user.id,
                "role": "member",
                "last_read_seq": await chat_repository.last_seq(db, chat_id=chat_id),
            },
        )
        member = Member(
            chat_id=chat_id,
            user_id=user.id,
            username=user.username,
            role=MemberRole.member,
            joined_at=membership.joined_at,
        )

        async def after_commit() -> None:
            topic = f"chat:{chat_id}"
            hub.subscribe_user(member.user_id, topic)
            hub.publish(topic, MemberJoined(member=member))
            status = presence.published.get(member.user_id)
            if status is not None:
                hub.publish(
                    topic,
                    PresenceChanged(presence=UserPresence(user_id=member.user_id, status=status)),
                )

        return after_commit

    async def join_room(self, db: AsyncSession, *, chat_id: int, user: User) -> Room:
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        refusal = await policy.join_refusal(db, room=room, user_id=user.id)
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        try:
            after_commit = await self.join_write_step(db, chat_id=chat_id, user=user)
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
        await run_after_commit(after_commit)
        return room

    async def leave_room(self, db: AsyncSession, *, chat_id: int, user: User) -> None:
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        membership = await chat_member_repository.get(db, (chat_id, user.id))
        if membership is None:
            raise HTTPException(status_code=404, detail="You are not a member of this room")
        if not policy.can_leave(room=room, user_id=user.id):
            raise HTTPException(status_code=403, detail="The owner cannot leave the room")
        await chat_member_repository.remove(db, id=(chat_id, user.id))
        await db.commit()
        await run_after_commit(
            lambda: hub.revoke_membership(user.id, chat_id, MembershipCause.left)
        )

    async def update_settings(
        self, db: AsyncSession, *, chat_id: int, obj_in: RoomUpdate, user: User
    ) -> Room:
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if not policy.can_manage_room(room=room, user_id=user.id):
            raise HTTPException(status_code=403, detail="Only the owner can change room settings")
        was_public = room.visibility == "public"
        now_public = obj_in.visibility is RoomVisibility.public
        to_public = not was_public and now_public
        name_changed = obj_in.name != room.name
        description_changed = obj_in.description != room.description
        try:
            await room_repository.update(
                db,
                db_obj=room,
                obj_in={
                    "name": obj_in.name,
                    "description": obj_in.description,
                    "visibility": obj_in.visibility.value,
                },
            )
            invitee_ids = (
                await room_invitation_repository.delete_for_room(db, chat_id=chat_id)
                if to_public
                else []
            )
            banned = (
                await room_ban_repository.banned_usernames_by_room(db, chat_ids=[chat_id])
                if to_public
                else {}
            )
            room_out = RoomSchema.model_validate(room)
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            if (
                isinstance(exc.orig, psycopg.Error)
                and exc.orig.diag.constraint_name == "uq_rooms_name"
            ):
                raise HTTPException(status_code=409, detail="This room name is taken") from exc
            raise

        async def after_commit() -> None:
            hub.publish(f"chat:{chat_id}", RoomUpdated(room=room_out))
            for invitee_id in invitee_ids:
                hub.publish(
                    f"user:{invitee_id}",
                    InvitationDeleted(invitation=InvitationRef(chat_id=chat_id)),
                )
            if was_public and not now_public:
                await run_after_commit(partial(xmpp_client.destroy_room, chat_id))
            if to_public:
                await run_after_commit(
                    partial(
                        xmpp_client.create_room,
                        chat_id,
                        title=obj_in.name,
                        description=obj_in.description,
                    )
                )
                for username in banned.get(chat_id, ()):
                    await run_after_commit(
                        partial(xmpp_client.set_affiliation, chat_id, username, "outcast")
                    )
            if was_public and now_public:
                if name_changed:
                    await run_after_commit(
                        partial(xmpp_client.set_room_option, chat_id, "title", obj_in.name)
                    )
                if description_changed:
                    await run_after_commit(
                        partial(
                            xmpp_client.set_room_option, chat_id, "description", obj_in.description
                        )
                    )

        await run_after_commit(after_commit)
        return room

    async def delete_write_step(self, db: AsyncSession, *, chat_id: int) -> AfterCommit:
        member_ids = await chat_member_repository.user_ids(db, chat_id=chat_id)
        blob_keys = await attachment_repository.storage_keys_by_chat(db, chat_id=chat_id)
        invitee_ids = await room_invitation_repository.delete_for_room(db, chat_id=chat_id)
        room = await room_repository.get(db, chat_id)
        assert room is not None
        public = room.visibility == "public"
        await chat_repository.delete_chat(db, chat_id=chat_id)

        async def after_commit() -> None:
            for member_id in member_ids:
                await hub.revoke_membership(member_id, chat_id, MembershipCause.deleted)
            for invitee_id in invitee_ids:
                hub.publish(
                    f"user:{invitee_id}",
                    InvitationDeleted(invitation=InvitationRef(chat_id=chat_id)),
                )
            for key in blob_keys:
                try:
                    await asyncio.to_thread(
                        (settings.UPLOAD_DIR / str(key)).unlink, missing_ok=True
                    )
                except OSError:
                    logger.warning("Could not remove blob %s after room delete", key, exc_info=True)
            if public:
                await run_after_commit(partial(xmpp_client.destroy_room, chat_id))

        return after_commit

    async def delete_room(self, db: AsyncSession, *, chat_id: int, user: User) -> None:
        room = await room_repository.get_for_update(db, chat_id=chat_id)
        if room is None:
            raise HTTPException(status_code=404, detail="Room not found")
        if not policy.can_manage_room(room=room, user_id=user.id):
            raise HTTPException(status_code=403, detail="Only the owner can delete the room")
        after_commit = await self.delete_write_step(db, chat_id=chat_id)
        await db.commit()
        await run_after_commit(after_commit)

    async def list_catalog(
        self, db: AsyncSession, *, q: str, skip: int, limit: int, user: User
    ) -> tuple[list[CatalogRoom], int]:
        rooms = await room_repository.list_public(db, q=q, skip=skip, limit=limit)
        total = await room_repository.count_public(db, q=q)
        chat_ids = [room.chat_id for room in rooms]
        counts = await chat_member_repository.count_by_chats(db, chat_ids=chat_ids)
        member_of = await chat_member_repository.member_chat_ids(
            db, user_id=user.id, chat_ids=chat_ids
        )
        banned_from = await policy.banned_room_ids(db, user_id=user.id, chat_ids=chat_ids)
        items = [
            CatalogRoom(
                **RoomSchema.model_validate(room).model_dump(),
                member_count=counts.get(room.chat_id, 0),
                is_member=room.chat_id in member_of,
                is_banned=room.chat_id in banned_from,
            )
            for room in rooms
        ]
        return items, total


room_service = RoomService()
