import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Text,
    UniqueConstraint,
    Uuid,
    and_,
    func,
)
from sqlalchemy.orm import Mapped, foreign, mapped_column, relationship, remote

from app.db.base import Base
from app.models.attachment import Attachment
from app.models.user import User


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("chat_id", "seq", name="uq_messages_chat_seq"),
        UniqueConstraint("chat_id", "author_id", "client_msg_id", name="uq_messages_client_msg"),
        CheckConstraint("octet_length(text) <= 3072", name="ck_messages_text_size"),
        CheckConstraint(
            "reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq)",
            name="ck_messages_reply_to_seq",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(BigInteger)
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    text: Mapped[str] = mapped_column(Text)
    client_msg_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reply_to_seq: Mapped[int | None] = mapped_column(BigInteger)

    author: Mapped[User | None] = relationship()
    reply_to: Mapped["Message | None"] = relationship(
        primaryjoin=lambda: and_(
            foreign(Message.chat_id) == remote(Message.chat_id),
            foreign(Message.reply_to_seq) == remote(Message.seq),
        ),
        viewonly=True,
        lazy="raise",
    )
    attachment: Mapped["Attachment | None"] = relationship(
        primaryjoin=lambda: and_(
            foreign(Attachment.chat_id) == Message.chat_id,
            foreign(Attachment.message_seq) == Message.seq,
        ),
        viewonly=True,
        lazy="raise",
    )
