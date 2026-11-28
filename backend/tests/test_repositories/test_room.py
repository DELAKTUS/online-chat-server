import pytest
from sqlalchemy.exc import IntegrityError

from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from tests.test_policy import make_chat, make_room


async def test_the_owners_membership_row_cannot_become_a_member(db, user):
    chat_id = await make_room(db, user.id, "general")
    owner_row = await chat_member_repository.get(db, (chat_id, user.id))

    with pytest.raises(IntegrityError, match="fk_rooms_owner_admin"):
        await chat_member_repository.update(db, db_obj=owner_row, obj_in={"role": "member"})


async def test_the_owners_membership_row_cannot_be_deleted_while_the_room_exists(db, user):
    chat_id = await make_room(db, user.id, "general")

    with pytest.raises(IntegrityError, match="fk_rooms_owner_admin"):
        await chat_member_repository.remove(db, id=(chat_id, user.id))


async def test_a_non_owner_admin_row_moves_between_admin_and_member(db, user, bob):
    chat_id = await make_room(db, user.id, "general")
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    row = await chat_member_repository.get(db, (chat_id, bob.id))

    await chat_member_repository.update(db, db_obj=row, obj_in={"role": "admin"})
    await chat_member_repository.update(db, db_obj=row, obj_in={"role": "member"})

    assert (await chat_member_repository.get(db, (chat_id, bob.id))).role == "member"


async def test_a_room_whose_owner_role_is_not_admin_is_refused(db, user):
    chat_id = await make_chat(db, user.id, role="admin")

    with pytest.raises(IntegrityError, match="ck_rooms_owner_role_admin"):
        await room_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "name": "general",
                "visibility": "public",
                "owner_id": user.id,
                "owner_role": "member",
            },
        )
