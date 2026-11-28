from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class ChatMember(Base):
    __tablename__ = "chat_members"
    __table_args__ = (
        PrimaryKeyConstraint("chat_id", "user_id", name="pk_chat_members"),
        CheckConstraint("role IN ('admin', 'member')", name="ck_chat_members_role"),
        UniqueConstraint("chat_id", "user_id", "role", name="uq_chat_members_chat_user_role"),
    )

    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(8))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_read_seq: Mapped[int] = mapped_column(BigInteger, server_default="0")

    user: Mapped[User] = relationship()
