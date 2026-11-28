from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.user import USERNAME_PATTERN, UserRef

MAX_DESCRIPTION_LENGTH = 200


class RoomVisibility(StrEnum):
    public = "public"
    private = "private"


class RoomCreate(BaseModel):
    name: str
    description: str = ""
    visibility: RoomVisibility = RoomVisibility.public

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        value = value.lower()
        if not USERNAME_PATTERN.fullmatch(value):
            raise PydanticCustomError(
                "room_name_format",
                "Room name must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen",
            )
        return value

    @field_validator("description")
    @classmethod
    def _validate_description(cls, value: str) -> str:
        value = value.strip()
        if "\n" in value or "\r" in value:
            raise PydanticCustomError("room_description_line", "Description must be a single line")
        if len(value) > MAX_DESCRIPTION_LENGTH:
            raise PydanticCustomError(
                "room_description_length", "Description must be at most 200 characters"
            )
        return value


class RoomUpdate(RoomCreate):
    description: str
    visibility: RoomVisibility


class Room(BaseModel):
    chat_id: int
    name: str
    description: str
    visibility: RoomVisibility
    owner_id: int
    owner: UserRef
    model_config = ConfigDict(from_attributes=True)


class CatalogRoom(Room):
    member_count: int
    is_member: bool
    is_banned: bool
