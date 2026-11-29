from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.config import Settings, settings
from app.services.xmpp_client import XmppClient, XmppUnavailable

BASE = "http://ejabberd:5281/api"
ROOM = {"room": "room-7", "service": "conference.a.chat.test"}


@pytest.fixture(autouse=True)
def clean_xmpp_environment(monkeypatch):
    for name in (
        "XMPP_API_URL",
        "XMPP_API_TIMEOUT_SECONDS",
        "XMPP_DOMAIN",
        "XMPP_MUC_DOMAIN",
        "XMPP_PEER_DOMAIN",
        "XMPP_API_ENABLED",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def post(monkeypatch):
    mock = AsyncMock()
    mock.return_value = httpx.Response(200, json=0, request=httpx.Request("POST", BASE))
    monkeypatch.setattr(httpx.AsyncClient, "post", mock)
    return mock


def answer(post, status: int, body) -> None:
    post.return_value = httpx.Response(status, json=body, request=httpx.Request("POST", BASE))


def test_defaults_point_at_the_compose_ejabberd():
    defaults = Settings()

    assert defaults.XMPP_API_URL == BASE
    assert defaults.XMPP_API_TIMEOUT_SECONDS == 5.0
    assert defaults.XMPP_DOMAIN == "a.chat.test"
    assert defaults.XMPP_MUC_DOMAIN == "conference.a.chat.test"
    assert defaults.XMPP_PEER_DOMAIN == "b.chat.test"
    assert defaults.XMPP_API_ENABLED is True


async def test_disabled_client_sends_nothing(monkeypatch, post):
    monkeypatch.setattr(settings, "XMPP_API_ENABLED", False)

    assert await XmppClient().add_roster_item("alice", "bob") is None
    post.assert_not_awaited()


async def test_disabled_client_answers_empty_reads(monkeypatch, post):
    monkeypatch.setattr(settings, "XMPP_API_ENABLED", False)
    client = XmppClient()

    assert await client.connected_users_info() == []
    assert await client.incoming_s2s_number() == 0
    assert await client.outgoing_s2s_number() == 0
    post.assert_not_awaited()


async def test_call_uses_the_timeout_from_settings(monkeypatch, post):
    seen = []
    real = httpx.AsyncClient.__init__

    def spy(self, *args, **kwargs):
        seen.append(kwargs["timeout"])
        real(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", spy)
    monkeypatch.setattr(settings, "XMPP_API_TIMEOUT_SECONDS", 1.5)

    await XmppClient().kick("alice")

    assert seen == [1.5]


COMMANDS = [
    (
        lambda c: c.add_roster_item("alice", "bob"),
        "add_rosteritem",
        {
            "localuser": "alice",
            "localhost": "a.chat.test",
            "user": "bob",
            "host": "a.chat.test",
            "nick": "bob",
            "groups": ["Friends"],
            "subs": "both",
        },
    ),
    (
        lambda c: c.delete_roster_item("alice", "bob"),
        "delete_rosteritem",
        {"localuser": "alice", "localhost": "a.chat.test", "user": "bob", "host": "a.chat.test"},
    ),
    (
        lambda c: c.list_roster_items("both"),
        "process_rosteritems",
        {"action": "list", "subs": "both", "asks": "any", "users": "any", "contacts": "any"},
    ),
    (lambda c: c.kick("alice"), "kick_user", {"user": "alice", "host": "a.chat.test"}),
    (lambda c: c.unregister("alice"), "unregister", {"user": "alice", "host": "a.chat.test"}),
    (
        lambda c: c.remove_mam_for_user("alice"),
        "remove_mam_for_user",
        {"user": "alice", "host": "a.chat.test"},
    ),
    (
        lambda c: c.create_room(7, title="General", description="Talk"),
        "create_room_with_opts",
        {
            **ROOM,
            "host": "a.chat.test",
            "options": [
                {"name": "title", "value": "General"},
                {"name": "description", "value": "Talk"},
            ],
        },
    ),
    (lambda c: c.destroy_room(7), "destroy_room", ROOM),
    (
        lambda c: c.set_room_option(7, "title", "New"),
        "change_room_option",
        {**ROOM, "option": "title", "value": "New"},
    ),
    (
        lambda c: c.set_affiliation(7, "bob", "outcast"),
        "set_room_affiliation",
        {**ROOM, "user": "bob", "host": "a.chat.test", "affiliation": "outcast"},
    ),
    (lambda c: c.room_affiliations(7), "get_room_affiliations", ROOM),
    (lambda c: c.room_options(7), "get_room_options", ROOM),
    (lambda c: c.connected_users_info(), "connected_users_info", {}),
    (lambda c: c.incoming_s2s_number(), "incoming_s2s_number", {}),
    (lambda c: c.outgoing_s2s_number(), "outgoing_s2s_number", {}),
    (
        lambda c: c.online_rooms(),
        "muc_online_rooms",
        {"service": "conference.a.chat.test"},
    ),
]


@pytest.mark.parametrize(("invoke", "command", "body"), COMMANDS, ids=[c[1] for c in COMMANDS])
async def test_helper_posts_the_ejabberd_request_shape(post, invoke, command, body):
    answer(post, 200, [])

    await invoke(XmppClient())

    post.assert_awaited_once()
    assert post.await_args.args[0] == f"{BASE}/{command}"
    assert post.await_args.kwargs == {"json": body}


async def test_list_roster_items_returns_user_contact_pairs(post):
    answer(post, 200, [{"user": "alice@a.chat.test", "contact": "bob@a.chat.test"}])

    items = await XmppClient().list_roster_items("any", contacts="bob@a.chat.test")

    assert items == [("alice@a.chat.test", "bob@a.chat.test")]
    assert post.await_args.kwargs["json"]["contacts"] == "bob@a.chat.test"


async def test_non_200_answer_raises_xmpp_unavailable(post):
    answer(post, 403, "forbidden")

    with pytest.raises(XmppUnavailable, match="kick_user: 403"):
        await XmppClient().kick("alice")


@pytest.mark.parametrize(
    "read", ["connected_users_info", "incoming_s2s_number", "outgoing_s2s_number"]
)
@pytest.mark.parametrize("failure", [500, httpx.ConnectError("refused")], ids=["500", "transport"])
async def test_admin_reads_raise_xmpp_unavailable(post, read, failure):
    if isinstance(failure, int):
        answer(post, failure, "boom")
    else:
        post.side_effect = failure

    with pytest.raises(XmppUnavailable):
        await getattr(XmppClient(), read)()


async def test_connected_users_info_and_counts_return_the_ejabberd_answers(post):
    client = XmppClient()
    users = [{"jid": "alice@a.chat.test/r", "connection": "c2s_tls", "uptime": 5}]

    answer(post, 200, users)
    assert await client.connected_users_info() == users
    answer(post, 200, 3)
    assert await client.incoming_s2s_number() == 3
    assert await client.outgoing_s2s_number() == 3


async def test_transport_error_raises_xmpp_unavailable(post):
    post.side_effect = httpx.ConnectError("refused")

    with pytest.raises(XmppUnavailable):
        await XmppClient().kick("alice")


async def test_create_room_treats_an_existing_room_as_success(post):
    answer(post, 400, "Room already exists")

    await XmppClient().create_room(7, title="General", description="")


async def test_create_room_raises_on_any_other_bad_request(post):
    answer(post, 400, "Invalid option")

    with pytest.raises(XmppUnavailable):
        await XmppClient().create_room(7, title="General", description="")
