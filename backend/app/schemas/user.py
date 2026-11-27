from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class UserBase(BaseModel):
    email: EmailStr
    username: str


class UserCreate(UserBase):
    password: str


class UserInDBBase(UserBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class User(UserInDBBase):
    pass
