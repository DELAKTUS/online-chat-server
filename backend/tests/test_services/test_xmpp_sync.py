from unittest.mock import call

import pytest

from app import policy
from app.services.friend_request import friend_request_service
from app.services.xmpp_client import XmppUnavailable
from app.services.xmpp_sync import xmpp_sync
from tests.test_policy import ban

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


def write_calls(xmpp_calls) -> list:
    return [c for c in xmpp_calls.await_args_list if c.args[0] != "process_rosteritems"]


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


async def test_an_unreachable_ejabberd_propagates_out_of_the_roster_pass(db, xmpp_calls):
    xmpp_calls.side_effect = XmppUnavailable("down")

    with pytest.raises(XmppUnavailable):
        await xmpp_sync.reconcile_rosters(db)
