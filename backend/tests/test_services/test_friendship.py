from sqlalchemy import func, select

from app.models.friendship import Friendship
from app.services.friend_request import friend_request_service
from app.services.friendship import friendship_service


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
