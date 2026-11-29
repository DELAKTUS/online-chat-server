from sqlalchemy import PrimaryKeyConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RegisteredUsername(Base):
    __tablename__ = "usernames"
    __table_args__ = (PrimaryKeyConstraint("username", name="pk_usernames"),)

    username: Mapped[str] = mapped_column(String(32))
