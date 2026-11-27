from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

from app.schemas.message import Message


class MessageCreated(BaseModel):
    type: Literal["message.created"] = "message.created"
    message: Message


ServerEvent = Annotated[MessageCreated, Field(discriminator="type")]
server_event_adapter: TypeAdapter[ServerEvent] = TypeAdapter(ServerEvent)
