from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.user import Username, UserRef

MAX_TEXT_LENGTH = 500


class FriendRequestCreate(BaseModel):
    username: Username
    text: str | None = None

    @field_validator("text")
    @classmethod
    def _normalize_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value:
            raise PydanticCustomError("text_nul", "Message cannot contain NUL characters")
        value = value.strip()
        if len(value) > MAX_TEXT_LENGTH:
            raise PydanticCustomError("text_too_long", "Message is too long (max 500 characters)")
        return value or None


class FriendRequestRef(BaseModel):
    id: int


class FriendRequest(BaseModel):
    id: int
    sender_id: int
    sender: UserRef
    recipient_id: int
    recipient: UserRef
    text: str | None
    model_config = ConfigDict(from_attributes=True)
