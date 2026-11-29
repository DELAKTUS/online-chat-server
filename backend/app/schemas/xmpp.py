from enum import StrEnum

from pydantic import BaseModel, Field


class XmppAuthOp(StrEnum):
    auth = "auth"
    isuser = "isuser"
    removeuser = "removeuser"


class XmppAuthRequest(BaseModel):
    op: XmppAuthOp
    username: str = Field(max_length=64)
    password: str = Field(default="", max_length=128)


class XmppAuthResult(BaseModel):
    result: bool
