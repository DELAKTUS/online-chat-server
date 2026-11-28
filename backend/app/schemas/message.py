import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.attachment import Attachment as AttachmentSchema
from app.schemas.user import UserRef

MAX_MESSAGE_BYTES = 3072
MAX_SEQ = 9223372036854775807
SNIPPET_LENGTH = 100


def quote_snippet(text: str) -> str:
    line = next((line for line in text.splitlines() if line.strip()), "")
    return line[:SNIPPET_LENGTH] + "…" if len(line) > SNIPPET_LENGTH else line


class MessageText(BaseModel):
    text: str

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


class MessageCreate(MessageText):
    client_msg_id: uuid.UUID
    reply_to_seq: int | None = Field(None, ge=1, le=MAX_SEQ)
    attachment_id: int | None = Field(None, ge=1, le=2147483647)
    comment: str | None = None


class MessageUpdate(MessageText):
    pass


class _WithSnippet(BaseModel):
    text: str
    snippet: str = ""
    model_config = ConfigDict(
        from_attributes=True, json_schema_serialization_defaults_required=True
    )

    @model_validator(mode="after")
    def _fill_snippet(self) -> Self:
        self.snippet = quote_snippet(self.text)
        return self


class MessageQuote(_WithSnippet):
    seq: int
    author_id: int | None
    author: UserRef | None
    text: str = Field(exclude=True)


class Message(_WithSnippet):
    chat_id: int
    seq: int
    created_at: datetime
    edited_at: datetime | None
    author_id: int | None
    author: UserRef | None
    client_msg_id: uuid.UUID | None
    reply_to_seq: int | None
    reply_to: MessageQuote | None
    attachment: AttachmentSchema | None


class MessagePage(BaseModel):
    items: list[Message]
    has_more: bool
