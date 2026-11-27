from pydantic import BaseModel

from app.models.room_ban import RoomBan
from app.repositories.base import BaseRepository


class RoomBanRepository(BaseRepository[RoomBan, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(RoomBan)


room_ban_repository = RoomBanRepository()
