from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("name", name="uq_rooms_name"),
        CheckConstraint("name ~ '^[a-z0-9._-]{3,32}$'", name="ck_rooms_name_format"),
        CheckConstraint("char_length(description) <= 200", name="ck_rooms_description_length"),
        CheckConstraint("visibility IN ('public', 'private')", name="ck_rooms_visibility"),
        CheckConstraint("owner_role = 'admin'", name="ck_rooms_owner_role_admin"),
        ForeignKeyConstraint(
            ["chat_id", "owner_id", "owner_role"],
            ["chat_members.chat_id", "chat_members.user_id", "chat_members.role"],
            name="fk_rooms_owner_admin",
        ),
    )

    chat_id: Mapped[int] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(32))
    description: Mapped[str] = mapped_column(String(200), server_default="")
    visibility: Mapped[str] = mapped_column(String(8))
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    owner_role: Mapped[str] = mapped_column(String(8), server_default="admin")

    owner: Mapped[User] = relationship()
