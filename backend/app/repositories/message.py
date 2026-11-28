from typing import Any

from pydantic import BaseModel
from sqlalchemy import Select, Subquery, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, contains_eager

from app.models.attachment import Attachment
from app.models.message import Message
from app.models.user import User
from app.repositories.base import BaseRepository


def with_relations(page: Subquery) -> Select[Any]:
    paged = aliased(Message, page)
    author_probe = select(User).where(User.id == page.c.author_id).limit(1).lateral()
    reply_probe = (
        select(Message)
        .where(Message.chat_id == page.c.chat_id, Message.seq == page.c.reply_to_seq)
        .limit(1)
        .lateral()
    )
    reply_author_probe = select(User).where(User.id == reply_probe.c.author_id).limit(1).lateral()
    reply_attachment_probe = (
        select(Attachment)
        .where(
            Attachment.chat_id == reply_probe.c.chat_id, Attachment.message_seq == reply_probe.c.seq
        )
        .limit(1)
        .lateral()
    )
    attachment_probe = (
        select(Attachment)
        .where(Attachment.chat_id == page.c.chat_id, Attachment.message_seq == page.c.seq)
        .limit(1)
        .lateral()
    )
    author = aliased(User, author_probe)
    reply = aliased(Message, reply_probe)
    reply_author = aliased(User, reply_author_probe)
    reply_attachment = aliased(Attachment, reply_attachment_probe)
    attachment = aliased(Attachment, attachment_probe)
    return (
        select(paged)
        .outerjoin(author_probe, true())
        .outerjoin(reply_probe, true())
        .outerjoin(reply_author_probe, true())
        .outerjoin(reply_attachment_probe, true())
        .outerjoin(attachment_probe, true())
        .options(
            contains_eager(paged.author.of_type(author)),
            contains_eager(paged.reply_to.of_type(reply)).options(
                contains_eager(reply.author.of_type(reply_author)),
                contains_eager(reply.attachment.of_type(reply_attachment)),
            ),
            contains_eager(paged.attachment.of_type(attachment)),
        )
    )


class MessageRepository(BaseRepository[Message, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Message)

    async def get_page(
        self,
        db: AsyncSession,
        *,
        chat_id: int,
        before_seq: int | None,
        after_seq: int | None,
        limit: int,
    ) -> list[Message]:
        ascending = after_seq is not None
        keyset = select(Message).where(Message.chat_id == chat_id)
        if after_seq is not None:
            keyset = keyset.where(Message.seq > after_seq)
        elif before_seq is not None:
            keyset = keyset.where(Message.seq < before_seq)
        page = (
            keyset.order_by(Message.seq if ascending else Message.seq.desc())
            .limit(limit + 1)
            .subquery()
        )
        stmt = with_relations(page).order_by(page.c.seq if ascending else page.c.seq.desc())
        return list(await db.scalars(stmt))

    async def get_for_update(self, db: AsyncSession, *, chat_id: int, seq: int) -> Message | None:
        stmt = (
            select(Message).where(Message.chat_id == chat_id, Message.seq == seq).with_for_update()
        )
        return await db.scalar(stmt)

    async def get_loaded(self, db: AsyncSession, *, chat_id: int, seq: int) -> Message | None:
        page = select(Message).where(Message.chat_id == chat_id, Message.seq == seq).subquery()
        stmt = with_relations(page).execution_options(populate_existing=True)
        return await db.scalar(stmt)


message_repository = MessageRepository()
