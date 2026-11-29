from sqlalchemy import func, select

from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friend_request import FriendRequest
from app.models.friendship import Friendship
from app.services.friend_request import friend_request_service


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
