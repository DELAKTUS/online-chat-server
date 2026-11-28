from sqlalchemy import CheckConstraint, ForeignKey, PrimaryKeyConstraint, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DmPair(Base):
    __tablename__ = "dm_pairs"
    __table_args__ = (
        PrimaryKeyConstraint("user_low", "user_high", name="pk_dm_pairs"),
        UniqueConstraint("chat_id", name="uq_dm_pairs_chat_id"),
        CheckConstraint("user_low < user_high", name="ck_dm_pairs_order"),
    )

    user_low: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user_high: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"))
