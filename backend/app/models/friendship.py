from sqlalchemy import CheckConstraint, ForeignKey, PrimaryKeyConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (
        PrimaryKeyConstraint("user_low", "user_high", name="pk_friendships"),
        CheckConstraint("user_low < user_high", name="ck_friendships_order"),
    )

    user_low: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user_high: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
