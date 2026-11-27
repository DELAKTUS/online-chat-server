from pydantic import BaseModel

from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(User)


user_repository = UserRepository()
