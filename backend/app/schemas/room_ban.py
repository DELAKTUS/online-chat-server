from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.user import UserRef


class RoomBan(BaseModel):
    chat_id: int
    user_id: int
    user: UserRef
    banned_by: int | None
    banned_by_user: UserRef | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
