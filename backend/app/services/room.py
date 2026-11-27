import psycopg
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.room import Room
from app.models.user import User
from app.realtime.hub import AfterCommit, hub, run_after_commit
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.schemas.events import MemberJoined
from app.schemas.member import Member, MemberRole
from app.schemas.room import RoomCreate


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

        async def after_commit() -> None:
            topic = f"chat:{chat_id}"
            hub.subscribe_user(member.user_id, topic)
            hub.publish(topic, MemberJoined(member=member))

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


room_service = RoomService()
