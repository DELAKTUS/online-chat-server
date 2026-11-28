from pydantic import BaseModel, ConfigDict

from app.schemas.user import Username, UserRef


class FriendRequestCreate(BaseModel):
    username: Username
    text: str | None = None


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
