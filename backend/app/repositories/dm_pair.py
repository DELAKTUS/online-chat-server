from pydantic import BaseModel

from app.models.dm_pair import DmPair
from app.repositories.base import BaseRepository


class DmPairRepository(BaseRepository[DmPair, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(DmPair)


dm_pair_repository = DmPairRepository()
