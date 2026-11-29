from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.realtime.hub import AfterCommit, hub, run_after_commit
from app.realtime.presence import presence
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.friendship import friendship_repository
from app.repositories.user import user_repository
from app.schemas.events import FriendshipDeleted
from app.schemas.friendship import FriendshipRef
from app.services.xmpp_client import xmpp_client


async def announce_friendship_ended(chat_id: int, user_a: int, user_b: int) -> None:
    topic = f"chat:{chat_id}"
    for user_id in (user_a, user_b):
        presence.hidden.setdefault(user_id, set()).add(topic)
    for user_id in (user_a, user_b):
        async with hub.user_locks[user_id]:
            presence.hidden.setdefault(user_id, set()).add(topic)
    for user_id, partner_id in ((user_a, user_b), (user_b, user_a)):
        hub.publish(
            f"user:{user_id}",
            FriendshipDeleted(friendship=FriendshipRef(chat_id=chat_id, partner_id=partner_id)),
        )


class FriendshipService:
    async def remove_write_step(
        self, db: AsyncSession, *, user_id: int, friend_id: int
    ) -> AfterCommit | None:
        if not await friendship_repository.delete_pair(db, user_a=user_id, user_b=friend_id):
            return None
        dialog = await dm_pair_repository.get(
            db, (min(user_id, friend_id), max(user_id, friend_id))
        )
        assert dialog is not None
        chat_id = dialog.chat_id
        user = await user_repository.get(db, user_id)
        friend = await user_repository.get(db, friend_id)
        assert user is not None and friend is not None
        user_name, friend_name = user.username, friend.username

        async def after_commit() -> None:
            await announce_friendship_ended(chat_id, user_id, friend_id)
            await run_after_commit(lambda: xmpp_client.delete_roster_item(user_name, friend_name))
            await run_after_commit(lambda: xmpp_client.delete_roster_item(friend_name, user_name))

        return after_commit

    async def remove(self, db: AsyncSession, *, user: User, friend_id: int) -> None:
        user_id = user.id
        await friendship_repository.lock_pair(db, user_a=user_id, user_b=friend_id)
        work = await self.remove_write_step(db, user_id=user_id, friend_id=friend_id)
        if work is None:
            raise HTTPException(status_code=404, detail="This user is not your friend")
        await db.commit()
        await run_after_commit(work)


friendship_service = FriendshipService()
