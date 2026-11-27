from pydantic import BaseModel

from app.models.message import Message
from app.repositories.base import BaseRepository


class MessageRepository(BaseRepository[Message, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Message)


message_repository = MessageRepository()
