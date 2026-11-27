from fastapi import HTTPException
from sqlalchemy import Row
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.chat import Chat
from app.models.room import Room
from app.models.user import User
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository


class ChatService:
    async def list_for_user(self, db: AsyncSession, *, user_id: int) -> list[tuple[Chat, Room]]:
        return await chat_member_repository.list_chats_for_user(db, user_id=user_id)

    async def list_members(self, db: AsyncSession, *, chat_id: int, user: User) -> list[Row]:
        if await chat_repository.get(db, chat_id) is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not await policy.can_read_chat(db, user_id=user.id, chat_id=chat_id):
            raise HTTPException(status_code=403, detail="You are not a member of this chat")
        return await chat_member_repository.list_members(db, chat_id=chat_id)


chat_service = ChatService()
