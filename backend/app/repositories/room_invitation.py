from pydantic import BaseModel

from app.models.room_invitation import RoomInvitation
from app.repositories.base import BaseRepository


class RoomInvitationRepository(BaseRepository[RoomInvitation, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(RoomInvitation)


room_invitation_repository = RoomInvitationRepository()
