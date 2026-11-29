import logging

from sqlalchemy import func, select

from app.models.friendship import Friendship
from app.models.user_ban import UserBan
from app.services.friend_request import friend_request_service
from app.services.user_ban import user_ban_service
from app.services.xmpp_client import XmppUnavailable
from tests.test_api.test_user_bans import BANS_URL
from tests.test_services.test_friendship import delete_call


async def count(db, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def test_ban_write_step_leaves_the_commit_to_its_caller(db, user, bob, monkeypatch):
    await friend_request_service.accept_write_step(db, sender=user, recipient=bob)
    await db.commit()
    commits: list[str] = []
    commit = db.commit

    async def spy_commit() -> None:
        commits.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    _, work = await user_ban_service.ban_write_step(db, banner_id=user.id, banned=bob)

    assert work is not None
    assert commits == []
    assert await count(db, UserBan) == 1
    assert await count(db, Friendship) == 0
    await db.rollback()
    assert await count(db, UserBan) == 0
    assert await count(db, Friendship) == 1


async def test_ban_deletes_the_roster_pair_of_friends_only_when_the_after_commit_work_runs(
    db, user, bob, xmpp_calls
):
    await friend_request_service.accept_write_step(db, sender=user, recipient=bob)
    await db.commit()

    _, work = await user_ban_service.ban_write_step(db, banner_id=user.id, banned=bob)

    assert xmpp_calls.await_args_list == []
    await work()
    assert xmpp_calls.await_args_list == [delete_call("alice", "bob"), delete_call("bob", "alice")]


async def test_ban_deletes_the_roster_pair_of_users_who_were_never_friends(
    db, user, bob, xmpp_calls
):
    _, work = await user_ban_service.ban_write_step(db, banner_id=user.id, banned=bob)

    await work()

    assert xmpp_calls.await_args_list == [delete_call("alice", "bob"), delete_call("bob", "alice")]


async def test_a_failing_first_roster_delete_on_ban_still_lets_the_second_run(
    db, user, bob, xmpp_calls, caplog
):
    xmpp_calls.side_effect = [XmppUnavailable("down"), 0]
    _, work = await user_ban_service.ban_write_step(db, banner_id=user.id, banned=bob)

    with caplog.at_level(logging.WARNING):
        await work()

    assert xmpp_calls.await_args_list == [delete_call("alice", "bob"), delete_call("bob", "alice")]
    assert "Post-commit step failed" in caplog.text


async def test_ban_answers_201_and_keeps_the_ban_when_ejabberd_is_down(
    db, user, bob, signed_in_client, xmpp_calls
):
    xmpp_calls.side_effect = XmppUnavailable("down")

    response = await signed_in_client.post(BANS_URL, json={"username": "bob"})

    assert response.status_code == 201
    assert await count(db, UserBan) == 1


async def test_unban_makes_no_ejabberd_call(db, user, bob, signed_in_client, xmpp_calls):
    await user_ban_service.ban_write_step(db, banner_id=user.id, banned=bob)
    await db.commit()
    xmpp_calls.reset_mock()

    response = await signed_in_client.delete(f"{BANS_URL}{bob.id}")

    assert response.status_code == 204
    assert xmpp_calls.await_args_list == []
