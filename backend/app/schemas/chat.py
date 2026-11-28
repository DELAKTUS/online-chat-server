from enum import StrEnum

from pydantic import BaseModel

from app.schemas.room import Room


class ChatKind(StrEnum):
    room = "room"
    dm = "dm"


class ChatListItem(BaseModel):
    chat_id: int
    kind: ChatKind
    room: Room
    last_read_seq: int
    unread_count: int
