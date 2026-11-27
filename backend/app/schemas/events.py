from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

from app.schemas.message import Message


class MessageCreated(BaseModel):
    type: Literal["message.created"] = "message.created"
    message: Message


class MemberRef(BaseModel):
    chat_id: int
    user_id: int


class MembershipRef(BaseModel):
    chat_id: int


class MemberLeft(BaseModel):
    type: Literal["member.left"] = "member.left"
    member: MemberRef


class MembershipRevoked(BaseModel):
    type: Literal["membership.revoked"] = "membership.revoked"
    membership: MembershipRef


ServerEvent = Annotated[
    MessageCreated | MemberLeft | MembershipRevoked, Field(discriminator="type")
]
server_event_adapter: TypeAdapter[ServerEvent] = TypeAdapter(ServerEvent)
