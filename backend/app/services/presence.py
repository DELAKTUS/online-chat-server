from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.user import User
from app.realtime.presence import presence
from app.schemas.presence import UserPresence


class PresenceService:
    async def snapshot(self, db: AsyncSession, *, user: User) -> list[UserPresence]:
        frozen = set(await policy.frozen_dialog_ids(db, user_id=user.id))
        viewer_topics = {f"user:{user.id}"} | {
            f"chat:{chat_id}"
            for chat_id in await policy.readable_chat_ids(db, user_id=user.id)
            if chat_id not in frozen
        }
        return [
            UserPresence(user_id=user_id, status=status)
            for user_id, status in presence.published.items()
            if policy.can_see_presence(
                viewer_topics=viewer_topics, subject_topics=presence.topics_of(user_id)
            )
        ]


presence_service = PresenceService()
