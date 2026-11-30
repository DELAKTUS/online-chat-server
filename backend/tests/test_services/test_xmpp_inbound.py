from contextlib import asynccontextmanager

import pytest
from fastapi import HTTPException
from slixmpp.stanza import Message as Stanza
from sqlalchemy import delete, func, select

import app.services.xmpp_inbound as inbound
from app.models.friendship import Friendship
from app.models.message import Message
from app.services.message import message_service
from app.services.xmpp_gateway import xmpp_bridge
from app.services.xmpp_inbound import STRANGER_REFUSAL, deliver_jabber_message
from tests.test_policy import ban
from tests.test_services.test_xmpp_sync import befriend

GATEWAY = "gw.a.chat.test"
LOGIN = "a.chat.test"


class RecordingStream:
    default_ns = "jabber:component:accept"
    is_component = True
    use_message_ids = False

    def __init__(self) -> None:
        self.sent: list[Stanza] = []

    def send(self, stanza: Stanza) -> None:
        self.sent.append(stanza)


@pytest.fixture
def stream():
    return RecordingStream()


@pytest.fixture(autouse=True)
def inbound_session(db, monkeypatch):
    @asynccontextmanager
    async def reuse_session():
        yield db

    monkeypatch.setattr(inbound, "SessionLocal", reuse_session)


@pytest.fixture
def bridged(monkeypatch):
    calls = []

    async def record(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(xmpp_bridge, "send_dialog_message", record)
    return calls


def stanza(
    stream: RecordingStream,
    text: str | None,
    *,
    sender: str = f"bob@{LOGIN}",
    to: str = f"alice@{GATEWAY}",
    kind: str = "chat",
) -> Stanza:
    msg = Stanza(stream=stream)
    msg["from"] = sender
    msg["to"] = to
    msg["type"] = kind
    if text is not None:
        msg["body"] = text
    return msg


def error_of(stream: RecordingStream) -> tuple[str, str]:
    [reply] = stream.sent
    assert reply["type"] == "error"
    return reply["error"]["condition"], reply["error"]["text"]


async def stored(db) -> int:
    return await db.scalar(select(func.count()).select_from(Message))


async def test_a_message_from_a_friend_is_stored_and_bridged_to_the_partner(
    db, user, bob, stream, bridged
):
    await befriend(db, user, bob)

    await deliver_jabber_message(stanza(stream, "hello"))

    message = await db.scalar(select(Message))
    assert (message.text, message.author_id, message.client_msg_id) == ("hello", bob.id, None)
    assert stream.sent == []
    assert bridged == [{"author": "bob", "partner": "alice", "text": "hello"}]


async def test_a_stranger_is_refused_with_policy_violation_and_nothing_is_stored(
    db, user, bob, stream
):
    await deliver_jabber_message(stanza(stream, "hi"))

    assert error_of(stream) == ("policy-violation", STRANGER_REFUSAL)
    assert await stored(db) == 0


@pytest.mark.parametrize("banner_is_sender", [True, False])
async def test_a_ban_in_either_direction_is_refused_and_nothing_is_stored(
    db, user, bob, stream, banner_is_sender
):
    await befriend(db, user, bob)
    banner, banned = (bob, user) if banner_is_sender else (user, bob)
    await ban(db, banner, banned)

    await deliver_jabber_message(stanza(stream, "hi"))

    assert error_of(stream) == ("policy-violation", STRANGER_REFUSAL)
    assert await stored(db) == 0


async def test_a_frozen_dialog_is_refused_and_nothing_is_stored(db, user, bob, stream):
    await befriend(db, user, bob)
    await db.execute(delete(Friendship))
    await db.commit()

    await deliver_jabber_message(stanza(stream, "hi"))

    assert error_of(stream) == ("policy-violation", STRANGER_REFUSAL)
    assert await stored(db) == 0


async def test_3072_bytes_are_stored_and_3073_are_refused_as_not_acceptable(
    db, user, bob, stream, bridged
):
    await befriend(db, user, bob)
    limit = "é" * 1536

    await deliver_jabber_message(stanza(stream, limit))
    assert stream.sent == []
    assert await db.scalar(select(Message.text)) == limit

    await deliver_jabber_message(stanza(stream, limit + "a"))
    condition, _ = error_of(stream)
    assert condition == "not-acceptable"
    assert await stored(db) == 1


@pytest.mark.parametrize(
    ("sender", "to"),
    [
        ("bob@b.chat.test", f"alice@{GATEWAY}"),
        (f"nobody@{LOGIN}", f"alice@{GATEWAY}"),
        (f"bob@{LOGIN}", f"nobody@{GATEWAY}"),
        (f"bob@{LOGIN}", GATEWAY),
    ],
)
async def test_a_foreign_sender_or_an_unknown_user_gets_service_unavailable(
    db, user, bob, stream, sender, to
):
    await befriend(db, user, bob)

    await deliver_jabber_message(stanza(stream, "hi", sender=sender, to=to))

    condition, _ = error_of(stream)
    assert condition == "service-unavailable"
    assert await stored(db) == 0


@pytest.mark.parametrize(("text", "kind"), [(None, "chat"), ("hi", "error"), ("hi", "groupchat")])
async def test_a_stanza_without_a_body_or_of_another_type_is_ignored(
    db, user, bob, stream, text, kind
):
    await befriend(db, user, bob)

    await deliver_jabber_message(stanza(stream, text, kind=kind))

    assert stream.sent == []
    assert await stored(db) == 0


@pytest.mark.parametrize(
    ("status", "condition"),
    [(403, "policy-violation"), (422, "not-acceptable"), (500, "internal-server-error")],
)
async def test_a_refusal_raised_by_send_is_mapped_to_its_xmpp_condition(
    db, user, bob, stream, monkeypatch, status, condition
):
    await befriend(db, user, bob)

    async def refuse(*args, **kwargs):
        raise HTTPException(status_code=status, detail="because")

    monkeypatch.setattr(message_service, "send", refuse)

    await deliver_jabber_message(stanza(stream, "hi"))

    assert error_of(stream)[0] == condition


async def test_an_unexpected_failure_in_send_answers_internal_server_error(
    db, user, bob, stream, monkeypatch
):
    await befriend(db, user, bob)

    async def fail(*args, **kwargs):
        raise RuntimeError("database gone")

    monkeypatch.setattr(message_service, "send", fail)

    await deliver_jabber_message(stanza(stream, "hi"))

    assert error_of(stream)[0] == "internal-server-error"
