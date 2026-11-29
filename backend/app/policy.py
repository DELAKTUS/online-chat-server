from sqlalchemy.ext.asyncio import AsyncSession

from app.models.room import Room
from app.models.user import User
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.friendship import friendship_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.user_ban import user_ban_repository


async def readable_chat_ids(db: AsyncSession, *, user_id: int) -> list[int]:
    return await chat_member_repository.chat_ids_for_user(db, user_id=user_id)


async def frozen_dialog_ids(db: AsyncSession, *, user_id: int) -> list[int]:
    return await chat_member_repository.frozen_dialog_ids(db, user_id=user_id)


async def can_read_chat(db: AsyncSession, *, user_id: int, chat_id: int) -> bool:
    return await chat_member_repository.exists(db, chat_id=chat_id, user_id=user_id)


async def post_refusal(db: AsyncSession, *, user_id: int, chat_id: int) -> str | None:
    if not await can_read_chat(db, user_id=user_id, chat_id=chat_id):
        return "You are not a member of this chat"
    chat = await chat_repository.get(db, chat_id)
    if chat is not None and chat.kind == "dm":
        partner_id = await chat_member_repository.partner_id(db, chat_id=chat_id, user_id=user_id)
        if partner_id is None or not await messaging_allowed(db, user_a=user_id, user_b=partner_id):
            return "This conversation is read-only"
    return None


async def can_post(db: AsyncSession, *, user_id: int, chat_id: int) -> bool:
    return await post_refusal(db, user_id=user_id, chat_id=chat_id) is None


async def can_edit_message(
    db: AsyncSession, *, user_id: int, chat_id: int, author_id: int | None
) -> bool:
    return author_id == user_id and await can_post(db, user_id=user_id, chat_id=chat_id)


async def can_delete_message(
    db: AsyncSession, *, user_id: int, chat_id: int, author_id: int | None
) -> bool:
    if author_id == user_id and await can_post(db, user_id=user_id, chat_id=chat_id):
        return True
    return await is_room_admin(db, chat_id=chat_id, user_id=user_id)


async def banned_room_ids(db: AsyncSession, *, user_id: int, chat_ids: list[int]) -> set[int]:
    return await room_ban_repository.banned_chat_ids(db, user_id=user_id, chat_ids=chat_ids)


async def room_ban_refusal(db: AsyncSession, *, chat_id: int, user_id: int) -> str | None:
    if await banned_room_ids(db, user_id=user_id, chat_ids=[chat_id]):
        return "You are banned from this room"
    return None


async def join_refusal(db: AsyncSession, *, room: Room, user_id: int) -> str | None:
    if room.visibility == "private":
        return "This room can be joined only by invitation"
    return await room_ban_refusal(db, chat_id=room.chat_id, user_id=user_id)


async def messaging_allowed(db: AsyncSession, *, user_a: int, user_b: int) -> bool:
    return await friendship_repository.messaging_allowed(db, user_a=user_a, user_b=user_b)


async def messaging_username_pairs(db: AsyncSession) -> list[tuple[str, str]]:
    return await friendship_repository.messaging_username_pairs(db)


async def banned_either_way(db: AsyncSession, *, user_a: int, user_b: int) -> bool:
    return await user_ban_repository.exists_between(db, user_a=user_a, user_b=user_b)


async def has_banned(db: AsyncSession, *, banner_id: int, banned_id: int) -> bool:
    return await user_ban_repository.get(db, (banner_id, banned_id)) is not None


async def is_room_admin(db: AsyncSession, *, chat_id: int, user_id: int) -> bool:
    return await chat_member_repository.room_role(db, chat_id=chat_id, user_id=user_id) == "admin"


async def invite_refusal(db: AsyncSession, *, room: Room, inviter_id: int) -> str | None:
    if not await can_read_chat(db, user_id=inviter_id, chat_id=room.chat_id):
        return "You are not a member of this room"
    if room.visibility == "public":
        return "Public rooms are joined from the catalog"
    return None


def removal_refusal(*, room: Room, actor_id: int, target_id: int, target_role: str) -> str | None:
    if target_id == room.owner_id == actor_id:
        return "The owner cannot leave the room"
    if target_role == "admin" and actor_id != room.owner_id:
        return "Only the owner can ban an admin"
    return None


def demotion_refusal(*, room: Room, actor_id: int, target_id: int) -> str | None:
    if target_id == room.owner_id:
        return "The owner cannot lose admin rights"
    if target_id == actor_id:
        return "You cannot remove your own admin rights"
    return None


def can_see_presence(*, viewer_topics: set[str], subject_topics: set[str]) -> bool:
    return not viewer_topics.isdisjoint(subject_topics)


def can_manage_room(*, room: Room, user_id: int) -> bool:
    return room.owner_id == user_id


def can_leave(*, room: Room, user_id: int) -> bool:
    return room.owner_id != user_id


def can_use_upload(*, user_id: int, uploader_id: int | None) -> bool:
    return uploader_id == user_id


def can_view_site_admin(*, user: User) -> bool:
    return user.is_admin
