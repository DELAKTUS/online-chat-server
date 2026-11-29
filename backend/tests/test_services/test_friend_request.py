import logging
from unittest.mock import call

from sqlalchemy import func, select

from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friend_request import FriendRequest
from app.models.friendship import Friendship
from app.services.friend_request import friend_request_service
from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_friend_requests import accept_url, row_count, send_request


def roster_call(user: str, contact: str):
    return call(
        "add_rosteritem",
        {
            "localuser": user,
            "localhost": "a.chat.test",
            "user": contact,
            "host": "a.chat.test",
            "nick": contact,
            "groups": ["Friends"],
            "subs": "both",
        },
    )


async def request_count(db) -> int:
    return await db.scalar(select(func.count()).select_from(FriendRequest))


async def test_send_write_step_leaves_the_commit_to_its_caller(db, user, bob, monkeypatch):
    commits: list[str] = []
    commit = db.commit

    async def spy_commit() -> None:
        commits.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    await friend_request_service.send_write_step(db, sender=user, recipient=bob, text=None)

    assert commits == []
    assert await request_count(db) == 1
    await db.rollback()
    assert await request_count(db) == 0


async def test_accept_write_step_leaves_the_commit_to_its_caller(db, user, bob, monkeypatch):
    commits: list[str] = []
    commit = db.commit

    async def spy_commit() -> None:
        commits.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    await friend_request_service.accept_write_step(db, sender=user, recipient=bob)

    assert commits == []
    for model in (Friendship, DmPair, ChatMember):
        assert await db.scalar(select(func.count()).select_from(model)) > 0
    await db.rollback()
    for model in (Friendship, DmPair, ChatMember):
        assert await db.scalar(select(func.count()).select_from(model)) == 0


async def test_accept_writes_the_roster_pair_only_when_the_after_commit_work_runs(
    db, user, bob, xmpp_calls
):
    work = await friend_request_service.accept_write_step(db, sender=user, recipient=bob)

    assert xmpp_calls.await_args_list == []
    await work()

    assert xmpp_calls.await_args_list == [
        roster_call("alice", "bob"),
        roster_call("bob", "alice"),
    ]


async def test_a_failing_first_roster_call_still_lets_the_second_run(
    db, user, bob, xmpp_calls, caplog
):
    xmpp_calls.side_effect = [XmppUnavailable("down"), 0]
    work = await friend_request_service.accept_write_step(db, sender=user, recipient=bob)

    with caplog.at_level(logging.WARNING):
        await work()

    assert xmpp_calls.await_args_list == [
        roster_call("alice", "bob"),
        roster_call("bob", "alice"),
    ]
    assert "Post-commit step failed" in caplog.text


async def test_accept_answers_204_and_keeps_the_friendship_when_ejabberd_is_down(
    db, user, bob, signed_in_client, bob_client, xmpp_calls
):
    xmpp_calls.side_effect = XmppUnavailable("down")
    request_id = await send_request(signed_in_client, "bob")

    response = await bob_client.post(accept_url(request_id))

    assert response.status_code == 204
    assert await row_count(db, Friendship) == 1
    assert len(xmpp_calls.await_args_list) == 2
