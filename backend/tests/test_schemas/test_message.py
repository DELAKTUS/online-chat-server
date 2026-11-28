import pytest
from pydantic import ValidationError

from app.schemas.attachment import Attachment as AttachmentSchema
from app.schemas.message import MessageCreate, MessageQuote, quote_snippet

CLIENT_MSG_ID = "00000000-0000-4000-8000-000000000000"


def create(**fields) -> MessageCreate:
    return MessageCreate(client_msg_id=CLIENT_MSG_ID, **{"text": "hi", **fields})


def quote(text: str, name: str | None) -> MessageQuote:
    attachment = (
        AttachmentSchema(id=1, original_name=name, size=1, mime="text/plain", comment=None)
        if name
        else None
    )
    return MessageQuote(seq=1, author_id=None, author=None, text=text, attachment=attachment)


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


@pytest.mark.parametrize(
    ("comment", "stored"),
    [
        (None, None),
        ("  latest  ", "latest"),
        ("   ", None),
        ("  " + "a" * 3072 + "  ", "a" * 3072),
        ("😀" * 768, "😀" * 768),
    ],
)
def test_comment_is_trimmed_and_blank_becomes_none(comment, stored):
    assert create(attachment_id=5, comment=comment).comment == stored


@pytest.mark.parametrize(
    ("comment", "message"),
    [
        ("a\u0000b", "Comment cannot contain NUL characters"),
        ("a" * 3073, "Comment is too long (max 3 KB)"),
        ("a" + "😀" * 768, "Comment is too long (max 3 KB)"),
    ],
)
def test_comment_with_nul_or_over_3072_bytes_is_rejected(comment, message):
    with pytest.raises(ValidationError) as raised:
        create(attachment_id=5, comment=comment)
    assert raised.value.errors()[0]["msg"] == message


def test_blank_text_is_accepted_with_an_attachment():
    assert create(text="", attachment_id=5).text == ""


@pytest.mark.parametrize("text", ["", "  "])
def test_blank_text_without_an_attachment_is_rejected(text):
    with pytest.raises(ValidationError) as raised:
        create(text=text)
    assert raised.value.errors()[0]["msg"] == "Message cannot be empty"


def test_nul_text_is_rejected_with_an_attachment():
    with pytest.raises(ValidationError) as raised:
        create(text="a\u0000b", attachment_id=5)
    assert raised.value.errors()[0]["msg"] == "Message cannot contain NUL characters"


@pytest.mark.parametrize(
    ("text", "name", "snippet"),
    [
        ("", "spec-v3.pdf", "spec-v3.pdf"),
        ("", "n" * 150, "n" * 100 + "…"),
        ("hi", "spec-v3.pdf", "hi"),
        ("", None, ""),
    ],
)
def test_quote_falls_back_to_the_file_name_when_the_text_is_empty(text, name, snippet):
    assert quote(text, name).snippet == snippet


def test_quote_wire_shape_has_no_attachment():
    assert set(quote("", "spec-v3.pdf").model_dump()) == {"seq", "author_id", "author", "snippet"}
