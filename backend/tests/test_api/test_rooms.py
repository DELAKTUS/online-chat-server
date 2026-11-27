import pytest
from sqlalchemy.exc import IntegrityError

from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository


async def test_database_refuses_removing_the_owners_membership(db, user):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": user.id, "role": "admin"}
    )
    await room_repository.create(
        db,
        obj_in={"chat_id": chat_id, "name": "general", "visibility": "public", "owner_id": user.id},
    )
    await db.commit()

    with pytest.raises(IntegrityError) as raised:
        await chat_member_repository.remove(db, id=(chat_id, user.id))

    assert raised.value.orig.diag.constraint_name == "fk_rooms_owner_member"
