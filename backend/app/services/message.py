import psycopg
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.message import Message
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.chat import chat_repository
from app.repositories.message import message_repository
from app.schemas.events import MessageCreated
from app.schemas.message import Message as MessageSchema
from app.schemas.message import MessageCreate


class MessageService:
    async def send(
        self, db: AsyncSession, *, chat_id: int, obj_in: MessageCreate, user: User
    ) -> Message:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not await policy.can_post(db, user_id=user.id, chat_id=chat_id):
            raise HTTPException(status_code=403, detail="You are not a member of this chat")
        try:
            seq = await chat_repository.next_seq(db, chat_id=chat_id)
            message = await message_repository.create(
                db,
                obj_in={**obj_in.model_dump(), "chat_id": chat_id, "seq": seq, "author": user},
            )
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            if (
                isinstance(exc.orig, psycopg.Error)
                and exc.orig.diag.constraint_name == "uq_messages_client_msg"
            ):
                raise HTTPException(status_code=409, detail="Message already sent") from exc
            raise

        async def publish() -> None:
            hub.publish(
                f"chat:{chat_id}", MessageCreated(message=MessageSchema.model_validate(message))
            )

        await run_after_commit(publish)
        return message


message_service = MessageService()
