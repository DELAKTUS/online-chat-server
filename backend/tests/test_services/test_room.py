from sqlalchemy import func, select

from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.message import Message
from app.models.room import Room
from app.models.room_invitation import RoomInvitation
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_invitation import room_invitation_repository
from app.services.room import room_service

TABLES = (
    (Chat, Chat.id),
    (Room, Room.chat_id),
    (ChatMember, ChatMember.chat_id),
    (Message, Message.chat_id),
    (RoomInvitation, RoomInvitation.chat_id),
)


async def row_counts(db, chat_id: int) -> list[int]:
    return [
        await db.scalar(select(func.count()).select_from(model).where(column == chat_id))
        for model, column in TABLES
    ]


async def test_delete_write_step_leaves_the_commit_to_its_caller(
    db, user, bob, carol, add_message, monkeypatch
):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    for member, role in ((user, "admin"), (bob, "member")):
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": role}
        )
    await room_repository.create(
        db,
        obj_in={
            "chat_id": chat_id,
            "name": "core-team",
            "visibility": "private",
            "owner_id": user.id,
        },
    )
    await room_invitation_repository.create(
        db, obj_in={"chat_id": chat_id, "invitee_id": carol.id, "inviter_id": user.id}
    )
    await db.commit()
    await add_message(chat_id, user.id)
    await add_message(chat_id, bob.id)
    commits: list[str] = []
    commit = db.commit

    async def spy_commit() -> None:
        commits.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    await room_repository.get_for_update(db, chat_id=chat_id)
    await room_service.delete_write_step(db, chat_id=chat_id)

    assert commits == []
    assert await row_counts(db, chat_id) == [0, 0, 0, 0, 0]
    await db.rollback()
    assert await row_counts(db, chat_id) == [1, 1, 2, 2, 1]
