import uuid

from sqlalchemy import delete, event

from app.models.message import Message as MessageRow
from app.models.user import User
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.message import message_repository
from app.schemas.message import Message


async def test_a_page_with_replies_is_one_select(db, db_engine, user, bob):
    chat_id = (await chat_repository.create(db, obj_in={"kind": "room"})).id
    for member in (user, bob):
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": "member"}
        )
    authors = {1: user.id, 2: bob.id, 3: user.id, 4: bob.id, 5: user.id}
    replies = {3: 1, 4: 2, 5: 2}
    for seq, author_id in authors.items():
        await chat_repository.next_seq(db, chat_id=chat_id)
        await message_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "seq": seq,
                "author_id": author_id,
                "text": f"m{seq}",
                "client_msg_id": uuid.uuid4(),
                "reply_to_seq": replies.get(seq),
            },
        )
    await db.execute(delete(MessageRow).where(MessageRow.seq == 1))
    await db.execute(delete(User).where(User.id == bob.id))
    await db.commit()
    db.expire_all()
    statements: list[str] = []

    def record(conn, cursor, statement, *args):
        if statement.startswith("SELECT"):
            statements.append(statement)

    event.listen(db_engine.sync_engine, "before_cursor_execute", record)
    try:
        rows = await message_repository.get_page(
            db, chat_id=chat_id, before_seq=None, after_seq=None, limit=50
        )
        page = [Message.model_validate(row) for row in rows]
    finally:
        event.remove(db_engine.sync_engine, "before_cursor_execute", record)

    assert len(statements) == 1
    by_seq = {item.seq: item for item in page}
    assert by_seq[3].reply_to_seq == 1
    assert by_seq[3].reply_to is None
    assert by_seq[4].reply_to is not None
    assert (by_seq[4].reply_to.snippet, by_seq[4].reply_to.author) == ("m2", None)
