from enum import StrEnum

from pydantic import BaseModel

from app.schemas.room import Room
from app.schemas.user import UserRef


class ChatKind(StrEnum):
    room = "room"
    dm = "dm"


class ChatListItem(BaseModel):
    chat_id: int
    kind: ChatKind
    room: Room | None
    partner_id: int | None
    partner: UserRef | None
    can_post: bool
    last_read_seq: int
    unread_count: int
