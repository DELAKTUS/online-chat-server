from pydantic import BaseModel
from sqlalchemy import Row, and_, case, exists, func, literal, or_, select, true, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, joinedload

from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.message import Message
from app.models.room import Room
from app.models.user import User
from app.repositories.base import BaseRepository
from app.repositories.friendship import messaging_allowed_clause

UNREAD_CAP = 100

_unread_rows = (
    select(literal(1))
    .where(
        Message.chat_id == ChatMember.chat_id,
        Message.seq > ChatMember.last_read_seq,
        Message.author_id.is_distinct_from(ChatMember.user_id),
    )
    # Keep the capped scan on the chat/sequence index for old cursors.
    .order_by(Message.seq)
    .limit(UNREAD_CAP)
    .correlate(ChatMember)
    .subquery()
)
unread = select(func.count().label("unread_count")).select_from(_unread_rows).lateral()

_partner_member = aliased(ChatMember)
partner_lookup = (
    select(_partner_member.user_id)
    .where(
        _partner_member.chat_id == ChatMember.chat_id,
        _partner_member.user_id != ChatMember.user_id,
        Chat.kind == "dm",
    )
    .correlate(ChatMember, Chat)
    .limit(1)
    .lateral("partner")
)
_partner_user = aliased(User)


class ChatMemberRepository(BaseRepository[ChatMember, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(ChatMember)

    async def chat_ids_for_user(self, db: AsyncSession, *, user_id: int) -> list[int]:
        stmt = select(ChatMember.chat_id).where(ChatMember.user_id == user_id)
        return list(await db.scalars(stmt))

    async def frozen_dialog_ids(self, db: AsyncSession, *, user_id: int) -> list[int]:
        stmt = (
            select(ChatMember.chat_id)
            .join(Chat, Chat.id == ChatMember.chat_id)
            .outerjoin(partner_lookup, true())
            .where(
                ChatMember.user_id == user_id,
                Chat.kind == "dm",
                or_(
                    partner_lookup.c.user_id.is_(None),
                    ~messaging_allowed_clause(ChatMember.user_id, partner_lookup.c.user_id),
                ),
            )
        )
        return list(await db.scalars(stmt))

    async def list_chats_for_user(
        self, db: AsyncSession, *, user_id: int
    ) -> list[tuple[Chat, Room | None, int, int, User | None, bool]]:
        can_post = case(
            (Chat.kind == "room", true()),
            else_=and_(
                partner_lookup.c.user_id.is_not(None),
                messaging_allowed_clause(ChatMember.user_id, partner_lookup.c.user_id),
            ),
        ).label("can_post")
        stmt = (
            select(
                Chat,
                Room,
                ChatMember.last_read_seq,
                unread.c.unread_count,
                _partner_user,
                can_post,
            )
            .join(ChatMember, ChatMember.chat_id == Chat.id)
            .outerjoin(Room, Room.chat_id == Chat.id)
            .join(unread, true())
            .outerjoin(partner_lookup, true())
            .outerjoin(_partner_user, _partner_user.id == partner_lookup.c.user_id)
            .where(ChatMember.user_id == user_id)
            .options(joinedload(Room.owner))
        )
        return [tuple(row) for row in await db.execute(stmt)]

    async def advance_read_cursor(
        self, db: AsyncSession, *, chat_id: int, user_id: int, seq: int
    ) -> int | None:
        target = func.least(seq, Chat.last_seq)
        stmt = (
            update(ChatMember)
            .where(
                Chat.id == ChatMember.chat_id,
                ChatMember.chat_id == chat_id,
                ChatMember.user_id == user_id,
                ChatMember.last_read_seq < target,
            )
            .values(last_read_seq=target)
            .returning(ChatMember.last_read_seq)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def count_unread(self, db: AsyncSession, *, chat_id: int, user_id: int) -> int:
        stmt = (
            select(unread.c.unread_count)
            .select_from(ChatMember)
            .join(unread, true())
            .where(ChatMember.chat_id == chat_id, ChatMember.user_id == user_id)
        )
        return (await db.execute(stmt)).scalar_one()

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

    async def user_ids(self, db: AsyncSession, *, chat_id: int) -> list[int]:
        stmt = select(ChatMember.user_id).where(ChatMember.chat_id == chat_id)
        return list(await db.scalars(stmt))

    async def room_role(self, db: AsyncSession, *, chat_id: int, user_id: int) -> str | None:
        stmt = (
            select(ChatMember.role)
            .join(Chat, Chat.id == ChatMember.chat_id)
            .where(
                ChatMember.chat_id == chat_id,
                ChatMember.user_id == user_id,
                Chat.kind == "room",
            )
        )
        return await db.scalar(stmt)

    async def partner_id(self, db: AsyncSession, *, chat_id: int, user_id: int) -> int | None:
        stmt = (
            select(partner_lookup.c.user_id)
            .select_from(ChatMember)
            .join(Chat, Chat.id == ChatMember.chat_id)
            .outerjoin(partner_lookup, true())
            .where(ChatMember.chat_id == chat_id, ChatMember.user_id == user_id)
        )
        return await db.scalar(stmt)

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
