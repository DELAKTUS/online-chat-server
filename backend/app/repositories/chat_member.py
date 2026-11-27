from pydantic import BaseModel
from sqlalchemy import Row, case, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.room import Room
from app.models.user import User
from app.repositories.base import BaseRepository


class ChatMemberRepository(BaseRepository[ChatMember, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(ChatMember)

    async def chat_ids_for_user(self, db: AsyncSession, *, user_id: int) -> list[int]:
        stmt = select(ChatMember.chat_id).where(ChatMember.user_id == user_id)
        return list(await db.scalars(stmt))

    async def list_chats_for_user(
        self, db: AsyncSession, *, user_id: int
    ) -> list[tuple[Chat, Room]]:
        stmt = (
            select(Chat, Room)
            .join(ChatMember, ChatMember.chat_id == Chat.id)
            .join(Room, Room.chat_id == Chat.id)
            .where(ChatMember.user_id == user_id)
            .options(joinedload(Room.owner))
        )
        return [(chat, room) for chat, room in await db.execute(stmt)]

    async def list_members(self, db: AsyncSession, *, chat_id: int) -> list[Row]:
        stmt = (
            select(
                ChatMember.chat_id,
                ChatMember.user_id,
                User.username,
                case((ChatMember.user_id == Room.owner_id, "owner"), else_=ChatMember.role).label(
                    "role"
                ),
                ChatMember.joined_at,
            )
            .join(User, User.id == ChatMember.user_id)
            .outerjoin(Room, Room.chat_id == ChatMember.chat_id)
            .where(ChatMember.chat_id == chat_id)
        )
        return list(await db.execute(stmt))

    async def exists(self, db: AsyncSession, *, chat_id: int, user_id: int) -> bool:
        stmt = select(exists().where(ChatMember.chat_id == chat_id, ChatMember.user_id == user_id))
        return bool(await db.scalar(stmt))

    async def count_by_chats(self, db: AsyncSession, *, chat_ids: list[int]) -> dict[int, int]:
        stmt = (
            select(ChatMember.chat_id, func.count())
            .where(ChatMember.chat_id.in_(chat_ids))
            .group_by(ChatMember.chat_id)
        )
        return {chat_id: count for chat_id, count in await db.execute(stmt)}

    async def member_chat_ids(
        self, db: AsyncSession, *, user_id: int, chat_ids: list[int]
    ) -> set[int]:
        stmt = select(ChatMember.chat_id).where(
            ChatMember.user_id == user_id, ChatMember.chat_id.in_(chat_ids)
        )
        return set(await db.scalars(stmt))


chat_member_repository = ChatMemberRepository()
