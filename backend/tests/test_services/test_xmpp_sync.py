from unittest.mock import call

import pytest

from app import policy
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.services.friend_request import friend_request_service
from app.services.xmpp_client import XmppUnavailable
from app.services.xmpp_sync import xmpp_sync
from tests.test_policy import ban
from tests.test_services.test_room import create_room_call, room_call

DOMAIN = "a.chat.test"


def jid(name: str, domain: str = DOMAIN) -> str:
    return f"{name}@{domain}"


def roster_item(user: str, contact: str) -> dict[str, str]:
    return {"user": user, "contact": contact}


def roster_call(command: str, user: str, contact: str, **args: object):
    return call(
        command,
        {"localuser": user, "localhost": DOMAIN, "user": contact, "host": DOMAIN, **args},
    )


def add_call(user: str, contact: str):
    return roster_call(
        "add_rosteritem", user, contact, nick=contact, groups=["Friends"], subs="both"
    )


@pytest.fixture
def roster(xmpp_calls):
    answers: dict[str, list[dict[str, str]]] = {"both": [], "any": []}

    async def answer(command: str, args: dict[str, object]):
        if command == "process_rosteritems":
            return answers[str(args["subs"])]
        return 0

    xmpp_calls.side_effect = answer
    return answers


READS = {"process_rosteritems", "muc_online_rooms", "get_room_options", "get_room_affiliations"}


def write_calls(xmpp_calls) -> list:
    return [c for c in xmpp_calls.await_args_list if c.args[0] not in READS]


async def befriend(db, sender, recipient) -> None:
    await friend_request_service.accept_write_step(db, sender=sender, recipient=recipient)
    await db.commit()


async def test_the_allowed_pairs_are_the_friendships_without_a_ban_either_way(db, user, bob, carol):
    await befriend(db, user, bob)
    await befriend(db, user, carol)
    await ban(db, carol, user)

    pairs = await policy.messaging_username_pairs(db)

    assert [frozenset(pair) for pair in pairs] == [frozenset({user.username, bob.username})]


async def test_rosters_gain_the_missing_items_and_lose_the_stale_ones_on_the_local_domain_only(
    db, user, bob, dave, xmpp_calls, roster
):
    await befriend(db, user, bob)
    alice, bobby, dan = user.username, bob.username, dave.username
    both = [roster_item(jid(alice), jid(bobby))]
    roster["both"] = both
    roster["any"] = [
        *both,
        roster_item(jid(bobby), jid(alice)),
        roster_item(jid(alice), jid(dan)),
        roster_item(jid(alice), jid("gate", "gw.a.chat.test")),
        roster_item(jid("carol"), jid(alice, "b.chat.test")),
    ]

    await xmpp_sync.reconcile_rosters(db)

    writes = write_calls(xmpp_calls)
    assert len(writes) == 2
    assert add_call(bobby, alice) in writes
    assert roster_call("delete_rosteritem", alice, dan) in writes


async def test_rosters_already_correct_cause_no_write(db, user, bob, xmpp_calls, roster):
    await befriend(db, user, bob)
    pairs = [
        roster_item(jid(user.username), jid(bob.username)),
        roster_item(jid(bob.username), jid(user.username)),
    ]
    roster["both"] = pairs
    roster["any"] = pairs

    await xmpp_sync.reconcile_rosters(db)

    assert write_calls(xmpp_calls) == []


async def test_a_pair_banned_while_ejabberd_is_read_is_not_added_back(
    db, user, bob, xmpp_calls, roster
):
    await befriend(db, user, bob)
    answer = xmpp_calls.side_effect

    async def ban_during_read(command: str, args: dict[str, object]):
        if command == "process_rosteritems" and args["subs"] == "any":
            await ban(db, bob, user)
        return await answer(command, args)

    xmpp_calls.side_effect = ban_during_read

    await xmpp_sync.reconcile_rosters(db)

    assert write_calls(xmpp_calls) == []


async def test_stale_roster_items_are_deleted_before_a_failing_add_aborts_the_pass(
    db, user, bob, dave, xmpp_calls, roster
):
    await befriend(db, user, bob)
    roster["any"] = [roster_item(jid(user.username), jid(dave.username))]
    answer = xmpp_calls.side_effect

    async def add_fails(command: str, args: dict[str, object]):
        if command == "add_rosteritem":
            raise XmppUnavailable("down")
        return await answer(command, args)

    xmpp_calls.side_effect = add_fails

    with pytest.raises(XmppUnavailable):
        await xmpp_sync.reconcile_rosters(db)

    assert roster_call("delete_rosteritem", user.username, dave.username) in write_calls(xmpp_calls)


async def test_an_unreachable_ejabberd_propagates_out_of_the_roster_pass(db, xmpp_calls):
    xmpp_calls.side_effect = XmppUnavailable("down")

    with pytest.raises(XmppUnavailable):
        await xmpp_sync.reconcile_rosters(db)


LIVE_ROOM_OPTIONS = {
    "allow_change_subj": "false",
    "allow_private_messages_from_visitors": "nobody",
    "allow_query_users": "false",
    "allow_subscription": "false",
    "allow_user_invites": "false",
    "allow_visitor_nickchange": "true",
    "allow_visitor_status": "true",
    "allow_voice_requests": "false",
    "allowpm": "none",
    "anonymous": "false",
    "captcha_protected": "false",
    "captcha_whitelist": "{0,nil}",
    "description": "hi",
    "enable_hats": "true",
    "lang": "en",
    "logging": "false",
    "mam": "false",
    "max_users": "1000",
    "members_by_default": "true",
    "members_only": "false",
    "moderated": "false",
    "password": "",
    "password_protected": "false",
    "persistent": "true",
    "presence_broadcast": "[moderator,participant,visitor]",
    "public": "true",
    "public_list": "true",
    "pubsub": "",
    "title": "lobby",
    "vcard": "",
    "vcard_xupdate": "undefined",
    "voice_request_min_interval": "1800",
}


def room_options(title: str, description: str) -> dict[str, str]:
    return {**LIVE_ROOM_OPTIONS, "title": title, "description": description}


def outcast_entry(name: str, domain: str = DOMAIN, affiliation: str = "outcast") -> dict[str, str]:
    return {"affiliation": affiliation, "jid": jid(name, domain), "reason": ""}


def muc_jid(chat_id: int | str) -> str:
    return f"room-{chat_id}@conference.a.chat.test"


@pytest.fixture
def muc(xmpp_calls):
    state: dict = {"rooms": [], "options": {}, "affiliations": {}}

    async def answer(command: str, args: dict[str, object]):
        match command:
            case "muc_online_rooms":
                return state["rooms"]
            case "get_room_options":
                return state["options"][args["room"]]
            case "get_room_affiliations":
                return state["affiliations"].get(args["room"], [])
        return 0

    xmpp_calls.side_effect = answer
    return state


async def make_room(db, owner, name: str, description: str = "", visibility: str = "public") -> int:
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": owner.id, "role": "admin"}
    )
    await room_repository.create(
        db,
        obj_in={
            "chat_id": chat_id,
            "name": name,
            "description": description,
            "visibility": visibility,
            "owner_id": owner.id,
        },
    )
    await db.commit()
    return chat_id


async def ban_from_room(db, chat_id: int, banned, banner) -> None:
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": banned.id, "banned_by": banner.id}
    )
    await db.commit()


def set_affiliation_call(chat_id: int, username: str, affiliation: str):
    return room_call(
        "set_room_affiliation", chat_id, user=username, host=DOMAIN, affiliation=affiliation
    )


async def test_rooms_are_created_for_public_rooms_and_destroyed_when_none_is_left(
    db, user, xmpp_calls, muc
):
    lobby = await make_room(db, user, "lobby", "hi")
    hall = await make_room(db, user, "hall")
    private = await make_room(db, user, "secret", visibility="private")
    muc["rooms"] = [muc_jid(hall), muc_jid(99999), "lounge@conference.a.chat.test"]
    muc["options"][f"room-{hall}"] = room_options("hall", "")
    muc["options"]["room-99999"] = room_options("gone", "")

    await xmpp_sync.reconcile_rooms(db)

    writes = write_calls(xmpp_calls)
    assert len(writes) == 2
    assert create_room_call(lobby, "lobby", "hi") in writes
    assert room_call("destroy_room", 99999) in writes
    assert all(c.args[1]["room"] != f"room-{private}" and "lounge" not in str(c) for c in writes)


async def test_a_differing_title_or_description_is_set_and_matching_options_make_no_call(
    db, user, xmpp_calls, muc
):
    hall = await make_room(db, user, "hall", "big")
    muc["rooms"] = [muc_jid(hall)]
    muc["options"][f"room-{hall}"] = room_options("old", "big")

    await xmpp_sync.reconcile_rooms(db)

    assert write_calls(xmpp_calls) == [
        room_call("change_room_option", hall, option="title", value="hall")
    ]

    xmpp_calls.reset_mock()
    muc["options"][f"room-{hall}"] = room_options("hall", "")

    await xmpp_sync.reconcile_rooms(db)

    assert write_calls(xmpp_calls) == [
        room_call("change_room_option", hall, option="description", value="big")
    ]

    xmpp_calls.reset_mock()
    muc["options"][f"room-{hall}"] = room_options("hall", "big")

    await xmpp_sync.reconcile_rooms(db)

    assert write_calls(xmpp_calls) == []


async def test_outcasts_become_exactly_the_banned_users_of_the_local_domain(
    db, user, bob, carol, xmpp_calls, muc
):
    hall = await make_room(db, user, "hall")
    await ban_from_room(db, hall, bob, user)
    muc["rooms"] = [muc_jid(hall)]
    muc["options"][f"room-{hall}"] = room_options("hall", "")
    muc["affiliations"][f"room-{hall}"] = [
        outcast_entry(carol.username),
        outcast_entry("dave", "b.chat.test"),
        outcast_entry("erin", affiliation="member"),
    ]

    await xmpp_sync.reconcile_rooms(db)

    writes = write_calls(xmpp_calls)
    assert len(writes) == 2
    assert set_affiliation_call(hall, bob.username, "outcast") in writes
    assert set_affiliation_call(hall, carol.username, "none") in writes


async def test_an_outcast_set_while_the_database_is_read_is_not_reset(
    db, user, bob, xmpp_calls, muc
):
    hall = await make_room(db, user, "hall")
    muc["rooms"] = [muc_jid(hall)]
    muc["options"][f"room-{hall}"] = room_options("hall", "")
    answer = xmpp_calls.side_effect

    async def ban_during_read(command: str, args: dict[str, object]):
        if command == "get_room_affiliations":
            await ban_from_room(db, hall, bob, user)
            return [outcast_entry(bob.username)]
        return await answer(command, args)

    xmpp_calls.side_effect = ban_during_read

    await xmpp_sync.reconcile_rooms(db)

    assert write_calls(xmpp_calls) == []


async def test_a_created_room_gets_its_banned_users_as_outcasts_after_the_create(
    db, user, dave, xmpp_calls, muc
):
    lobby = await make_room(db, user, "lobby", "hi")
    await ban_from_room(db, lobby, dave, user)

    await xmpp_sync.reconcile_rooms(db)

    assert write_calls(xmpp_calls) == [
        create_room_call(lobby, "lobby", "hi"),
        set_affiliation_call(lobby, dave.username, "outcast"),
    ]


async def test_reconcile_runs_the_roster_pass_and_the_room_pass(db, user, bob, xmpp_calls, muc):
    await befriend(db, user, bob)
    lobby = await make_room(db, user, "lobby", "hi")
    muc_calls = xmpp_calls.side_effect

    async def answer(command: str, args: dict[str, object]):
        if command == "process_rosteritems":
            return []
        return await muc_calls(command, args)

    xmpp_calls.side_effect = answer

    await xmpp_sync.reconcile(db)

    writes = write_calls(xmpp_calls)
    assert add_call(user.username, bob.username) in writes
    assert create_room_call(lobby, "lobby", "hi") in writes
