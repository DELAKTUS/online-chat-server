import pytest
from pydantic import ValidationError

from app.schemas.friend_request import FriendRequestCreate


def text_of(text: str | None) -> str | None:
    return FriendRequestCreate(username="bob", text=text).text


def test_text_is_trimmed():
    assert text_of("  hi  ") == "hi"


@pytest.mark.parametrize("raw", ["", "   ", None])
def test_blank_text_becomes_none(raw):
    assert text_of(raw) is None


def test_omitted_text_is_none():
    assert FriendRequestCreate(username="bob").text is None


def test_the_limit_counts_characters_after_the_trim():
    assert text_of("é" * 500) == "é" * 500
    assert text_of(f"  {'é' * 500}  ") == "é" * 500


def test_text_over_500_characters_is_rejected():
    with pytest.raises(ValidationError) as exc:
        text_of("é" * 501)

    assert exc.value.errors()[0]["msg"] == "Message is too long (max 500 characters)"


def test_a_nul_character_is_rejected():
    with pytest.raises(ValidationError) as exc:
        text_of("a\x00b")

    assert exc.value.errors()[0]["msg"] == "Message cannot contain NUL characters"
