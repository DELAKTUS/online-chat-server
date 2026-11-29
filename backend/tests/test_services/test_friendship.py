import logging
from unittest.mock import call

from sqlalchemy import func, select

from app.models.friendship import Friendship
from app.services.friend_request import friend_request_service
from app.services.friendship import friendship_service
from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_friend_requests import befriend
from tests.test_api.test_friends import FRIENDS_URL


def delete_call(user: str, contact: str):
    return call(
        "delete_rosteritem",
        {"localuser": user, "localhost": "a.chat.test", "user": contact, "host": "a.chat.test"},
    )


async def friendship_count(db) -> int:
    return await db.scalar(select(func.count()).select_from(Friendship))


async def test_remove_write_step_leaves_the_commit_to_its_caller(db, user, bob, monkeypatch):
    await friend_request_service.accept_write_step(db, sender=user, recipient=bob)
    await db.commit()
    commits: list[str] = []
    commit = db.commit

    async def spy_commit() -> None:
        commits.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    work = await friendship_service.remove_write_step(db, user_id=user.id, friend_id=bob.id)

    assert work is not None
    assert commits == []
    assert await friendship_count(db) == 0
    await db.rollback()
    assert await friendship_count(db) == 1


async def test_remove_deletes_the_roster_pair_only_when_the_after_commit_work_runs(
    db, user, bob, xmpp_calls
):
    await friend_request_service.accept_write_step(db, sender=user, recipient=bob)
    await db.commit()

    work = await friendship_service.remove_write_step(db, user_id=user.id, friend_id=bob.id)

    assert work is not None
    assert xmpp_calls.await_args_list == []
    await work()
    assert xmpp_calls.await_args_list == [delete_call("alice", "bob"), delete_call("bob", "alice")]


async def test_a_failing_first_roster_delete_still_lets_the_second_run(
    db, user, bob, xmpp_calls, caplog
):
    await friend_request_service.accept_write_step(db, sender=user, recipient=bob)
    await db.commit()
    xmpp_calls.side_effect = [XmppUnavailable("down"), 0]
    work = await friendship_service.remove_write_step(db, user_id=user.id, friend_id=bob.id)
    assert work is not None

    with caplog.at_level(logging.WARNING):
        await work()

    assert xmpp_calls.await_args_list == [delete_call("alice", "bob"), delete_call("bob", "alice")]
    assert "Post-commit step failed" in caplog.text


async def test_remove_answers_204_and_drops_the_friendship_when_ejabberd_is_down(
    db, user, bob, signed_in_client, bob_client, xmpp_calls
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    xmpp_calls.reset_mock()
    xmpp_calls.side_effect = XmppUnavailable("down")

    response = await signed_in_client.delete(f"{FRIENDS_URL}{bob.id}")

    assert response.status_code == 204
    assert await friendship_count(db) == 0
    assert xmpp_calls.await_args_list == [delete_call("alice", "bob"), delete_call("bob", "alice")]
