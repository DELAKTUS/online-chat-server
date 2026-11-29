from pydantic import BaseModel

from app.schemas.presence import PresenceStatus
from app.schemas.user import UserRef


class FriendshipPartner(UserRef):
    status: PresenceStatus


class Friendship(BaseModel):
    chat_id: int
    partner: FriendshipPartner


class FriendshipRef(BaseModel):
    chat_id: int
    partner_id: int
