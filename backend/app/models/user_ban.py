from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, PrimaryKeyConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class UserBan(Base):
    __tablename__ = "user_bans"
    __table_args__ = (
        PrimaryKeyConstraint("banner_id", "banned_id", name="pk_user_bans"),
        CheckConstraint("banner_id <> banned_id", name="ck_user_bans_not_self"),
    )

    banner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    banned_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    banned: Mapped[User] = relationship(foreign_keys=[banned_id])
