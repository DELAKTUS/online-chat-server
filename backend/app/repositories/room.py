from pydantic import BaseModel

from app.models.room import Room
from app.repositories.base import BaseRepository


class RoomRepository(BaseRepository[Room, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(Room)


room_repository = RoomRepository()
