from pydantic import BaseModel

from app.models.user_session import UserSession
from app.repositories.base import BaseRepository


class UserSessionRepository(BaseRepository[UserSession, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(UserSession)


user_session_repository = UserSessionRepository()
