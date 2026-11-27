from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Session(BaseModel):
    id: int
    client_label: str
    ip: str | None
    created_at: datetime
    expires_at: datetime
    is_current: bool = False
    model_config = ConfigDict(from_attributes=True)
