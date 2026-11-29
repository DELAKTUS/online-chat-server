import re
from datetime import datetime
from typing import Annotated

import email_validator
from email_validator import EmailNotValidError
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

RESERVED_USERNAMES = frozenset(
    {
        "admin",
        "administrator",
        "root",
        "system",
        "support",
        "postmaster",
        "abuse",
        "webmaster",
        "hostmaster",
        "noreply",
        "no-reply",
        "mailer-daemon",
        "xmpp",
    }
)
USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,32}")


# email-validator has no per-call switch for special-use TLDs such as .test and .local.
def _normalize_email(value: str) -> str:
    local, at, domain = value.strip().rpartition("@")
    head, dot, tld = domain.rpartition(".")
    stand_in = "x" * len(tld) if tld.lower() in email_validator.SPECIAL_USE_DOMAIN_NAMES else ""
    try:
        normalized = email_validator.validate_email(
            f"{local}{at}{head}{dot}{stand_in or tld}",
            check_deliverability=False,
            globally_deliverable=False,
        ).normalized
    except EmailNotValidError as exc:
        raise PydanticCustomError(
            "value_error",
            "value is not a valid email address: {reason}",
            {"reason": str(exc)},
        ) from exc
    return (normalized.removesuffix(stand_in) + tld if stand_in else normalized).lower()


def _normalize_username(value: str) -> str:
    value = value.lower()
    if not USERNAME_PATTERN.fullmatch(value):
        raise PydanticCustomError(
            "username_format",
            "Username must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen",
        )
    return value


Email = Annotated[str, AfterValidator(_normalize_email)]
Username = Annotated[str, AfterValidator(_normalize_username)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class UserBase(BaseModel):
    email: str
    username: str


class UserCreate(UserBase):
    email: Email
    username: Username
    password: Password

    @field_validator("username")
    @classmethod
    def _validate_username(cls, value: str) -> str:
        if value in RESERVED_USERNAMES:
            raise PydanticCustomError("username_reserved", "This username is reserved")
        return value


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: Password


class AccountDelete(BaseModel):
    current_password: str = Field(max_length=128)


class OwnedRoom(BaseModel):
    chat_id: int
    name: str
    member_count: int
    model_config = ConfigDict(from_attributes=True)


class UserInDBBase(UserBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class User(UserInDBBase):
    is_admin: bool


class UserRef(BaseModel):
    id: int
    username: str
    model_config = ConfigDict(from_attributes=True)
