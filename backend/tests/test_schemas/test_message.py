import pytest
from pydantic import ValidationError

from app.schemas.message import MessageCreate, quote_snippet


@pytest.mark.parametrize(
    ("text", "snippet"),
    [
        ("Hello team\nsecond", "Hello team"),
        ("\n  \nfirst\nsecond", "first"),
        ("a\r\nb", "a"),
        ("  \n ", ""),
        ("", ""),
    ],
)
def test_snippet_is_the_first_non_blank_line(text, snippet):
    assert quote_snippet(text) == snippet


@pytest.mark.parametrize("char", ["é", "😀"])
def test_snippet_counts_code_points_and_cuts_after_100(char):
    assert quote_snippet(char * 100) == char * 100
    assert quote_snippet(char * 101) == char * 100 + "…"


@pytest.mark.parametrize("reply_to_seq", [0, -1])
def test_reply_to_seq_below_one_is_rejected(reply_to_seq):
    with pytest.raises(ValidationError):
        MessageCreate(
            text="hi",
            client_msg_id="00000000-0000-4000-8000-000000000000",
            reply_to_seq=reply_to_seq,
        )
