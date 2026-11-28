from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict


class MemberRole(StrEnum):
    owner = "owner"
    admin = "admin"
    member = "member"


class MembershipCause(StrEnum):
    left = "left"
    removed = "removed"
    banned = "banned"
    deleted = "deleted"


class RoleUpdate(BaseModel):
    role: Literal[MemberRole.admin, MemberRole.member]


class Member(BaseModel):
    chat_id: int
    user_id: int
    username: str
    role: MemberRole
    joined_at: datetime
    model_config = ConfigDict(from_attributes=True)
