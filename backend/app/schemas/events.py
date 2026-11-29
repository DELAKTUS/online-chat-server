from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

from app.schemas.friend_request import FriendRequest, FriendRequestRef
from app.schemas.friendship import Friendship, FriendshipRef
from app.schemas.member import Member, MembershipCause
from app.schemas.message import MAX_SEQ, Message
from app.schemas.presence import UserPresence
from app.schemas.room import Room
from app.schemas.room_invitation import Invitation, InvitationRef
from app.schemas.user_ban import UserBan, UserBanRef


class MessageCreated(BaseModel):
    type: Literal["message.created"] = "message.created"
    message: Message


class MessageUpdated(BaseModel):
    type: Literal["message.updated"] = "message.updated"
    message: Message


class MessageRef(BaseModel):
    chat_id: int
    seq: int
    author_id: int | None


class MessageDeleted(BaseModel):
    type: Literal["message.deleted"] = "message.deleted"
    message: MessageRef


class MemberJoined(BaseModel):
    type: Literal["member.joined"] = "member.joined"
    member: Member


class MemberUpdated(BaseModel):
    type: Literal["member.updated"] = "member.updated"
    member: Member


class MemberRef(BaseModel):
    chat_id: int
    user_id: int


class DeletedUserRef(BaseModel):
    id: int


class UserDeleted(BaseModel):
    type: Literal["user.deleted"] = "user.deleted"
    user: DeletedUserRef


class MembershipRef(BaseModel):
    chat_id: int
    cause: MembershipCause


class MemberLeft(BaseModel):
    type: Literal["member.left"] = "member.left"
    member: MemberRef


class MembershipRevoked(BaseModel):
    type: Literal["membership.revoked"] = "membership.revoked"
    membership: MembershipRef


class TypingSignal(BaseModel):
    chat_id: int
    user_id: int
    username: str


class TypingStarted(BaseModel):
    type: Literal["typing.started"] = "typing.started"
    typing: TypingSignal


class PresenceChanged(BaseModel):
    type: Literal["presence.changed"] = "presence.changed"
    presence: UserPresence


class ReadState(BaseModel):
    chat_id: int
    last_read_seq: int
    unread_count: int


class ReadStateUpdated(BaseModel):
    type: Literal["read_state.updated"] = "read_state.updated"
    read_state: ReadState


class InvitationCreated(BaseModel):
    type: Literal["invitation.created"] = "invitation.created"
    invitation: Invitation


class InvitationDeleted(BaseModel):
    type: Literal["invitation.deleted"] = "invitation.deleted"
    invitation: InvitationRef


class FriendRequestCreated(BaseModel):
    type: Literal["friend_request.created"] = "friend_request.created"
    friend_request: FriendRequest


class FriendRequestDeleted(BaseModel):
    type: Literal["friend_request.deleted"] = "friend_request.deleted"
    friend_request: FriendRequestRef


class FriendshipCreated(BaseModel):
    type: Literal["friendship.created"] = "friendship.created"
    friendship: Friendship


class FriendshipDeleted(BaseModel):
    type: Literal["friendship.deleted"] = "friendship.deleted"
    friendship: FriendshipRef


class UserBanCreated(BaseModel):
    type: Literal["user_ban.created"] = "user_ban.created"
    user_ban: UserBan


class UserBanDeleted(BaseModel):
    type: Literal["user_ban.deleted"] = "user_ban.deleted"
    user_ban: UserBanRef


class RoomUpdated(BaseModel):
    type: Literal["room.updated"] = "room.updated"
    room: Room


ServerEvent = Annotated[
    MessageCreated
    | MessageUpdated
    | MessageDeleted
    | MemberJoined
    | MemberUpdated
    | MemberLeft
    | MembershipRevoked
    | TypingStarted
    | PresenceChanged
    | ReadStateUpdated
    | InvitationCreated
    | InvitationDeleted
    | FriendRequestCreated
    | FriendRequestDeleted
    | FriendshipCreated
    | FriendshipDeleted
    | UserBanCreated
    | UserBanDeleted
    | RoomUpdated
    | UserDeleted,
    Field(discriminator="type"),
]
server_event_adapter: TypeAdapter[ServerEvent] = TypeAdapter(ServerEvent)


class TypingTarget(BaseModel):
    chat_id: int = Field(ge=1, le=2147483647)


class Typing(BaseModel):
    type: Literal["typing"]
    typing: TypingTarget


class ActivityReport(BaseModel):
    idle_ms: int


class Activity(BaseModel):
    type: Literal["activity"]
    activity: ActivityReport


class ReadTarget(BaseModel):
    chat_id: int = Field(ge=1, le=2147483647)
    seq: int = Field(ge=1, le=MAX_SEQ)


class Read(BaseModel):
    type: Literal["read"]
    read: ReadTarget


ClientMessage = Annotated[Typing | Activity | Read, Field(discriminator="type")]
client_message_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)
