from pydantic import BaseModel, Field

from app.schemas.user import Password


class LoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)
    keep_signed_in: bool = True


class PasswordResetRequest(BaseModel):
    email: str = Field(max_length=254)


class PasswordResetRequested(BaseModel):
    inbox_url: str | None


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=1, max_length=128)
    new_password: Password
