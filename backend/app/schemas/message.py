import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.user import UserRef

MAX_MESSAGE_BYTES = 3072


class MessageCreate(BaseModel):
    text: str
    client_msg_id: uuid.UUID

    @field_validator("text")
    @classmethod
    def _validate_text(cls, value: str) -> str:
        if "\x00" in value:
            raise PydanticCustomError("message_nul", "Message cannot contain NUL characters")
        if not value.strip():
            raise PydanticCustomError("message_blank", "Message cannot be empty")
        if len(value.encode()) > MAX_MESSAGE_BYTES:
            raise PydanticCustomError("message_too_long", "Message is too long (max 3 KB)")
        return value


class Message(BaseModel):
    chat_id: int
    seq: int
    text: str
    created_at: datetime
    author_id: int | None
    author: UserRef | None
    client_msg_id: uuid.UUID | None
    model_config = ConfigDict(from_attributes=True)


class MessagePage(BaseModel):
    items: list[Message]
    has_more: bool
