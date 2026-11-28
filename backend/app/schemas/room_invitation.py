from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.room import Room
from app.schemas.user import Username, UserRef


class InvitationCreate(BaseModel):
    username: Username


class Invitation(BaseModel):
    chat_id: int
    room: Room
    inviter_id: int
    inviter: UserRef
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
