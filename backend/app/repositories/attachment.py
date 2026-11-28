from pydantic import BaseModel

from app.models.attachment import Attachment
from app.repositories.base import BaseRepository


class AttachmentRepository(BaseRepository[Attachment, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Attachment)


attachment_repository = AttachmentRepository()
