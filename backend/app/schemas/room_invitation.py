from pydantic import BaseModel

from app.schemas.user import Username


class InvitationCreate(BaseModel):
    username: Username
