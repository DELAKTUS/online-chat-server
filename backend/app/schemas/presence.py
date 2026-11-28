from enum import StrEnum

from pydantic import BaseModel


class PresenceStatus(StrEnum):
    online = "online"
    afk = "afk"
    offline = "offline"


class UserPresence(BaseModel):
    user_id: int
    status: PresenceStatus
