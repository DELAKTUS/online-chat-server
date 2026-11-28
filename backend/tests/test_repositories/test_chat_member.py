from sqlalchemy import delete, event

from app.models.message import Message
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository


async def test_the_chat_list_with_cursor_and_count_is_one_statement(
    db, db_engine, user, bob, add_message
):
    for name in ("one", "two", "three"):
        chat_id = (await chat_repository.create(db, obj_in={"kind": "room"})).id
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": user.id, "role": "admin"}
        )
        await room_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "name": name,
                "visibility": "public",
                "owner_id": user.id,
            },
        )
        await add_message(chat_id, bob.id)
    user_id = user.id
    db.expire_all()
    statements: list[str] = []

    def record(conn, cursor, statement, *args):
        if statement.startswith("SELECT"):
            statements.append(statement)

    event.listen(db_engine.sync_engine, "before_cursor_execute", record)
    try:
        rows = await chat_member_repository.list_chats_for_user(db, user_id=user_id)
        assert {room.owner.username for _, room, _, _ in rows} == {"alice"}
    finally:
        event.remove(db_engine.sync_engine, "before_cursor_execute", record)

    assert len(statements) == 1
    assert len(rows) == 3
    assert {(last_read_seq, unread_count) for _, _, last_read_seq, unread_count in rows} == {(0, 1)}


async def test_unread_after_the_cursor_skips_own_messages_and_gaps_and_reads_in_seq_order(
    db, db_engine, user, bob, add_message
):
    chat_id = (await chat_repository.create(db, obj_in={"kind": "room"})).id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": user.id, "role": "member"}
    )
    for author_id in (bob.id, user.id, None, bob.id, bob.id):
        await add_message(chat_id, author_id)
    await db.execute(delete(Message).where(Message.chat_id == chat_id, Message.seq == 4))
    await chat_member_repository.advance_read_cursor(db, chat_id=chat_id, user_id=user.id, seq=1)
    statements: list[str] = []

    def record(conn, cursor, statement, *args):
        if statement.startswith("SELECT"):
            statements.append(statement)

    event.listen(db_engine.sync_engine, "before_cursor_execute", record)
    try:
        count = await chat_member_repository.count_unread(db, chat_id=chat_id, user_id=user.id)
    finally:
        event.remove(db_engine.sync_engine, "before_cursor_execute", record)

    assert count == 2
    [statement] = statements
    assert "ORDER BY messages.seq" in statement
