import pytest
from pydantic import ValidationError

from app.schemas.room_invitation import InvitationCreate

USERNAME_MSG = "Username must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen"


@pytest.mark.parametrize(
    ("raw", "stored"),
    [("Bob", "bob"), ("ADMIN", "admin"), ("a.b_c-d", "a.b_c-d"), ("a" * 32, "a" * 32)],
)
def test_username_is_lowercased_and_reserved_names_are_accepted(raw, stored):
    assert InvitationCreate(username=raw).username == stored


@pytest.mark.parametrize("raw", ["", "ab", "a b", "bob!", "a" * 33, "ÄLICE"])
def test_username_format_rejected(raw):
    with pytest.raises(ValidationError) as exc:
        InvitationCreate(username=raw)
    assert exc.value.errors()[0]["msg"] == USERNAME_MSG
