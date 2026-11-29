import psycopg
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, NoResultFound
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.message import Message
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.attachment import attachment_repository
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.message import message_repository
from app.repositories.user import user_repository
from app.schemas.events import MessageCreated, MessageDeleted, MessageRef, MessageUpdated
from app.schemas.message import BridgedMessageCreate, MessagePage, MessageUpdate
from app.schemas.message import Message as MessageSchema
from app.services.xmpp_gateway import xmpp_bridge


class MessageService:
    async def send(
        self, db: AsyncSession, *, chat_id: int, obj_in: BridgedMessageCreate, user: User
    ) -> Message:
        chat = await chat_repository.get(db, chat_id)
        if chat is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        refusal = await policy.post_refusal(db, user_id=user.id, chat_id=chat_id)
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        try:
            try:
                seq = await chat_repository.next_seq(db, chat_id=chat_id)
            except NoResultFound:
                await db.rollback()
                raise HTTPException(status_code=404, detail="Chat not found") from None
            if obj_in.reply_to_seq is not None and obj_in.reply_to_seq >= seq:
                await db.rollback()
                raise HTTPException(
                    status_code=422, detail="The message you are replying to does not exist"
                )
            attachment = None
            if obj_in.attachment_id is not None:
                attachment = await attachment_repository.get_for_update(
                    db, attachment_id=obj_in.attachment_id
                )
                if (
                    attachment is None
                    or attachment.chat_id != chat_id
                    or not policy.can_use_upload(
                        user_id=user.id, uploader_id=attachment.uploader_id
                    )
                ):
                    await db.rollback()
                    raise HTTPException(status_code=404, detail="Attachment not found")
                if attachment.sent_at is not None:
                    await db.rollback()
                    raise HTTPException(status_code=409, detail="Attachment already sent")
            await message_repository.create(
                db,
                obj_in={
                    **obj_in.model_dump(exclude={"attachment_id", "comment"}),
                    "chat_id": chat_id,
                    "seq": seq,
                    "author": user,
                },
            )
            if attachment is not None:
                await attachment_repository.update(
                    db,
                    db_obj=attachment,
                    obj_in={"message_seq": seq, "sent_at": func.now(), "comment": obj_in.comment},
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

        loaded = await message_repository.get_loaded(db, chat_id=chat_id, seq=seq)
        assert loaded is not None

        async def publish() -> None:
            hub.publish(
                f"chat:{chat_id}", MessageCreated(message=MessageSchema.model_validate(loaded))
            )

        await run_after_commit(publish)

        if chat.kind == "dm" and obj_in.reply_to_seq is None:

            async def bridge() -> None:
                partner_id = await chat_member_repository.partner_id(
                    db, chat_id=chat_id, user_id=user.id
                )
                partner = await user_repository.get(db, partner_id)
                assert partner is not None
                lines = [loaded.text] if loaded.text.strip() else []
                if loaded.attachment is not None:
                    lines.append(f"[attachment: {loaded.attachment.original_name}]")
                await xmpp_bridge.send_dialog_message(
                    author=user.username, partner=partner.username, text="\n".join(lines)
                )

            await run_after_commit(bridge)
        return loaded

    async def edit_message(
        self, db: AsyncSession, *, chat_id: int, seq: int, obj_in: MessageUpdate, user: User
    ) -> Message:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        refusal = await policy.post_refusal(db, user_id=user.id, chat_id=chat_id)
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        message = await message_repository.get_for_update(db, chat_id=chat_id, seq=seq)
        if message is None:
            raise HTTPException(status_code=404, detail="This message no longer exists")
        if not await policy.can_edit_message(
            db, user_id=user.id, chat_id=chat_id, author_id=message.author_id
        ):
            raise HTTPException(status_code=403, detail="You can edit only your own messages")
        attachment = await attachment_repository.get_by_message(db, chat_id=chat_id, seq=seq)
        if attachment is None and not obj_in.text.strip():
            raise HTTPException(status_code=422, detail="Message cannot be empty")
        comment_changed = (
            attachment is not None
            and "comment" in obj_in.model_fields_set
            and obj_in.comment != attachment.comment
        )
        changed = message.text != obj_in.text or comment_changed
        if changed:
            await message_repository.update(
                db, db_obj=message, obj_in={"text": obj_in.text, "edited_at": func.now()}
            )
            if attachment and comment_changed:
                await attachment_repository.update(
                    db, db_obj=attachment, obj_in={"comment": obj_in.comment}
                )
            await db.commit()
        loaded = await message_repository.get_loaded(db, chat_id=chat_id, seq=seq)
        if loaded is None:
            raise HTTPException(status_code=404, detail="This message no longer exists")
        if changed:

            async def publish() -> None:
                hub.publish(
                    f"chat:{chat_id}", MessageUpdated(message=MessageSchema.model_validate(loaded))
                )

            await run_after_commit(publish)
        return loaded

    async def delete_message(self, db: AsyncSession, *, chat_id: int, seq: int, user: User) -> None:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        refusal = await policy.post_refusal(db, user_id=user.id, chat_id=chat_id)
        if refusal:
            raise HTTPException(status_code=403, detail=refusal)
        message = await message_repository.get_for_update(db, chat_id=chat_id, seq=seq)
        if message is None:
            raise HTTPException(status_code=404, detail="This message no longer exists")
        author_id = message.author_id
        if not await policy.can_delete_message(
            db, user_id=user.id, chat_id=chat_id, author_id=author_id
        ):
            raise HTTPException(status_code=403, detail="You can delete only your own messages")
        await message_repository.remove(db, id=message.id)
        await db.commit()

        async def publish() -> None:
            hub.publish(
                f"chat:{chat_id}",
                MessageDeleted(message=MessageRef(chat_id=chat_id, seq=seq, author_id=author_id)),
            )

        await run_after_commit(publish)

    async def history(
        self,
        db: AsyncSession,
        *,
        chat_id: int,
        before_seq: int | None,
        after_seq: int | None,
        limit: int,
        user: User,
    ) -> MessagePage:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not await policy.can_read_chat(db, user_id=user.id, chat_id=chat_id):
            raise HTTPException(status_code=403, detail="You are not a member of this chat")
        rows = await message_repository.get_page(
            db, chat_id=chat_id, before_seq=before_seq, after_seq=after_seq, limit=limit
        )
        page = rows[:limit]
        if after_seq is None:
            page.reverse()
        return MessagePage(
            items=[MessageSchema.model_validate(row) for row in page], has_more=len(rows) > limit
        )


message_service = MessageService()
