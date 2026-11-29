from sqlalchemy import func, select

from app.models.friendship import Friendship
from app.models.user_ban import UserBan
from app.services.friend_request import friend_request_service
from app.services.user_ban import user_ban_service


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
