from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.user import Username, UserRef


class UserBanCreate(BaseModel):
    username: Username


class UserBanRef(BaseModel):
    banned_id: int


class UserBan(BaseModel):
    banned_id: int
    banned: UserRef
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
