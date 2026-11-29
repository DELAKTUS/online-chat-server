from fastapi import HTTPException
from sqlalchemy import Row
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.chat import Chat
from app.models.room import Room
from app.models.user import User
from app.realtime.hub import hub, run_after_commit
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.schemas.events import ReadState, ReadStateUpdated


class ChatService:
    async def list_for_user(
        self, db: AsyncSession, *, user_id: int
    ) -> list[tuple[Chat, Room | None, int, int, User | None, bool]]:
        return await chat_member_repository.list_chats_for_user(db, user_id=user_id)

    async def mark_read(self, db: AsyncSession, *, user_id: int, chat_id: int, seq: int) -> None:
        if not await policy.can_read_chat(db, user_id=user_id, chat_id=chat_id):
            return
        cursor = await chat_member_repository.advance_read_cursor(
            db, chat_id=chat_id, user_id=user_id, seq=seq
        )
        if cursor is None:
            return
        unread_count = await chat_member_repository.count_unread(
            db, chat_id=chat_id, user_id=user_id
        )
        await db.commit()

        async def publish() -> None:
            hub.publish(
                f"user:{user_id}",
                ReadStateUpdated(
                    read_state=ReadState(
                        chat_id=chat_id, last_read_seq=cursor, unread_count=unread_count
                    )
                ),
            )

        await run_after_commit(publish)

    async def list_members(self, db: AsyncSession, *, chat_id: int, user: User) -> list[Row]:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not await policy.can_read_chat(db, user_id=user.id, chat_id=chat_id):
            raise HTTPException(status_code=403, detail="You are not a member of this chat")
        return await chat_member_repository.list_members(db, chat_id=chat_id)


chat_service = ChatService()
