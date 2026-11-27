import email_validator
import pytest
from email_validator import EmailNotValidError
from pydantic import EmailStr, TypeAdapter, ValidationError

import app.schemas.user
from app.schemas.user import UserCreate

USERNAME_MSG = "Username must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen"


def make(**overrides):
    return UserCreate(
        **{"email": "a@x.com", "username": "alice", "password": "12345678", **overrides}
    )


def first_msg(exc: pytest.ExceptionInfo[ValidationError]) -> str:
    return exc.value.errors()[0]["msg"]


@pytest.mark.parametrize(
    ("raw", "stored"),
    [
        ("a@b.test", "a@b.test"),
        ("me@chat.local", "me@chat.local"),
        ("x@localhost", "x@localhost"),
        ("A@Chat.LOCAL", "a@chat.local"),
        ("  a@x.com ", "a@x.com"),
    ],
)
def test_email_accepted(raw, stored):
    assert make(email=raw).email == stored


@pytest.mark.parametrize(
    "raw", ["a b@x.com", "a@@x.com", "@x.com", "a@", "plain", "a@-x.com", "a,b@x.com", "a@b.local."]
)
def test_email_rejected(raw):
    with pytest.raises(ValidationError):
        make(email=raw)


def test_special_use_relaxation_stays_inside_the_app_type():
    assert app.schemas.user.Email
    for address in ("a@b.test", "me@chat.local"):
        with pytest.raises(EmailNotValidError):
            email_validator.validate_email(address, check_deliverability=False)
        with pytest.raises(ValidationError):
            TypeAdapter(EmailStr).validate_python(address)


@pytest.mark.parametrize("raw", ["abc", "a" * 32, "a.b_c-d"])
def test_username_accepted(raw):
    assert make(username=raw).username == raw


def test_username_is_lowercased():
    assert make(username="Alice").username == "alice"


@pytest.mark.parametrize("raw", ["", "a", "ab", "a" * 33, "al ice", "ÄLICE", "алиса"])
def test_username_format_rejected(raw):
    with pytest.raises(ValidationError) as exc:
        make(username=raw)
    assert first_msg(exc) == USERNAME_MSG


@pytest.mark.parametrize(
    "raw",
    [
        *("admin", "administrator", "root", "system", "support", "postmaster"),
        *("abuse", "webmaster", "hostmaster", "noreply", "no-reply", "mailer-daemon", "xmpp"),
        *("Admin", "ROOT"),
    ],
)
def test_username_reserved_rejected(raw):
    with pytest.raises(ValidationError) as exc:
        make(username=raw)
    assert first_msg(exc) == "This username is reserved"


@pytest.mark.parametrize(("length", "ok"), [(7, False), (8, True), (128, True), (129, False)])
def test_password_length(length, ok):
    if ok:
        assert make(password="p" * length).password == "p" * length
    else:
        with pytest.raises(ValidationError):
            make(password="p" * length)
