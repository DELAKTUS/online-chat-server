from pydantic import BaseModel, ConfigDict


class Attachment(BaseModel):
    id: int
    original_name: str
    size: int
    mime: str
    comment: str | None

    model_config = ConfigDict(from_attributes=True)
