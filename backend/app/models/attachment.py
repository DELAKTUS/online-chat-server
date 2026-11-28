import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Attachment(Base):
    __tablename__ = "attachments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["chat_id", "message_seq"],
            ["messages.chat_id", "messages.seq"],
            ondelete="SET NULL (message_seq)",
            name="fk_attachments_message",
        ),
        UniqueConstraint("chat_id", "message_seq", name="uq_attachments_message"),
        UniqueConstraint("storage_key", name="uq_attachments_storage_key"),
        CheckConstraint("size <= 20971520", name="ck_attachments_size"),
        CheckConstraint(
            "mime NOT LIKE 'image/%' OR size <= 3145728", name="ck_attachments_image_size"
        ),
        CheckConstraint("octet_length(comment) <= 3072", name="ck_attachments_comment_size"),
        CheckConstraint(
            "message_seq IS NULL OR sent_at IS NOT NULL", name="ck_attachments_bound_is_sent"
        ),
        Index(
            "ix_attachments_pending_created_at",
            "created_at",
            postgresql_where=text("sent_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"))
    uploader_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    message_seq: Mapped[int | None] = mapped_column(BigInteger)
    storage_key: Mapped[uuid.UUID] = mapped_column(Uuid)
    original_name: Mapped[str] = mapped_column(String(255))
    size: Mapped[int] = mapped_column(BigInteger)
    mime: Mapped[str] = mapped_column(String(100))
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
