import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.room_invitation import RoomInvitation
from app.repositories.chat import chat_repository
from app.repositories.room_invitation import room_invitation_repository
from app.repositories.user import user_repository
from tests.test_policy import make_room


async def invite(db, chat_id: int, invitee_id: int, inviter_id: int) -> RoomInvitation:
    created = await room_invitation_repository.create(
        db, obj_in={"chat_id": chat_id, "invitee_id": invitee_id, "inviter_id": inviter_id}
    )
    await db.commit()
    return created


async def invitation_count(db) -> int:
    return await db.scalar(select(func.count()).select_from(RoomInvitation))


async def test_an_invitation_is_read_back_by_its_key_with_a_database_timestamp(db, user, bob):
    chat_id = await make_room(db, user.id, "secret", "private")

    await invite(db, chat_id, bob.id, user.id)
    found = await room_invitation_repository.get(db, (chat_id, bob.id))

    assert found is not None
    assert found.inviter_id == user.id
    assert found.created_at is not None


async def test_a_second_invitation_for_the_same_key_is_refused(db, user, bob, carol):
    chat_id = await make_room(db, user.id, "secret", "private")
    await invite(db, chat_id, bob.id, user.id)

    with pytest.raises(IntegrityError, match="pk_room_invitations"):
        await invite(db, chat_id, bob.id, carol.id)


async def test_an_invitation_needs_an_inviter(db, user, bob):
    chat_id = await make_room(db, user.id, "secret", "private")

    with pytest.raises(IntegrityError, match="inviter_id"):
        await room_invitation_repository.create(
            db, obj_in={"chat_id": chat_id, "invitee_id": bob.id, "inviter_id": None}
        )


async def test_deleting_the_chat_removes_its_invitations(db, user, bob):
    chat_id = await make_room(db, user.id, "secret", "private")
    await invite(db, chat_id, bob.id, user.id)

    await chat_repository.remove(db, id=chat_id)
    await db.commit()

    assert await invitation_count(db) == 0


async def test_deleting_the_invitee_removes_the_invitation(db, user, bob):
    chat_id = await make_room(db, user.id, "secret", "private")
    await invite(db, chat_id, bob.id, user.id)

    await user_repository.remove(db, id=bob.id)
    await db.commit()

    assert await invitation_count(db) == 0


async def test_deleting_the_inviter_removes_the_invitation(db, user, bob, carol):
    chat_id = await make_room(db, user.id, "secret", "private")
    await invite(db, chat_id, bob.id, carol.id)

    await user_repository.remove(db, id=carol.id)
    await db.commit()

    assert await invitation_count(db) == 0
