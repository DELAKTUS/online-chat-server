from sqlalchemy import CheckConstraint, Computed, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class FriendRequest(Base):
    __tablename__ = "friend_requests"
    __table_args__ = (
        CheckConstraint("sender_id <> recipient_id", name="ck_friend_requests_not_self"),
        UniqueConstraint("user_low", "user_high", name="uq_friend_requests_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    user_low: Mapped[int] = mapped_column(
        Computed("least(sender_id, recipient_id)", persisted=True)
    )
    user_high: Mapped[int] = mapped_column(
        Computed("greatest(sender_id, recipient_id)", persisted=True)
    )
    text: Mapped[str | None] = mapped_column(String(500))

    sender: Mapped[User] = relationship(foreign_keys=[sender_id])
    recipient: Mapped[User] = relationship(foreign_keys=[recipient_id])
