import uuid
from contextlib import contextmanager

import pytest
import pytest_asyncio
from sqlalchemy import delete, event, func, select
from sqlalchemy.exc import IntegrityError

from app.models.attachment import Attachment
from app.models.chat import Chat
from app.models.user import User
from app.repositories.attachment import attachment_repository
from app.repositories.chat import chat_repository
from app.repositories.message import message_repository

TWENTY_MB = 20_971_520
THREE_MB = 3_145_728


@pytest_asyncio.fixture(loop_scope="session")
async def chat_id(db):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    await db.commit()
    return chat.id


def row(chat_id: int, uploader_id: int | None, **overrides):
    return {
        "chat_id": chat_id,
        "uploader_id": uploader_id,
        "storage_key": uuid.uuid4(),
        "original_name": "notes.txt",
        "size": 5,
        "mime": "text/plain",
        **overrides,
    }


async def violated(db, obj_in) -> str:
    with pytest.raises(IntegrityError) as caught:
        async with db.begin_nested():
            await attachment_repository.create(db, obj_in=obj_in)
    return caught.value.orig.diag.constraint_name


async def test_a_second_attachment_on_one_message_is_refused(db, chat_id, user, add_message):
    seq = await add_message(chat_id, user.id)
    bound = {"message_seq": seq, "sent_at": func.now()}
    await attachment_repository.create(db, obj_in=row(chat_id, user.id, **bound))

    assert await violated(db, row(chat_id, user.id, **bound)) == "uq_attachments_message"


async def test_a_message_seq_that_exists_only_in_another_chat_is_refused(
    db, chat_id, user, add_message
):
    other = (await chat_repository.create(db, obj_in={"kind": "room"})).id
    seq = await add_message(other, user.id)

    obj_in = row(chat_id, user.id, message_seq=seq, sent_at=func.now())

    assert await violated(db, obj_in) == "fk_attachments_message"


async def test_size_is_capped_at_20_mb(db, chat_id, user):
    await attachment_repository.create(db, obj_in=row(chat_id, user.id, size=TWENTY_MB))

    assert await violated(db, row(chat_id, user.id, size=TWENTY_MB + 1)) == "ck_attachments_size"


async def test_an_image_is_capped_at_3_mb(db, chat_id, user):
    await attachment_repository.create(
        db, obj_in=row(chat_id, user.id, mime="image/png", size=THREE_MB)
    )

    obj_in = row(chat_id, user.id, mime="image/svg+xml", size=THREE_MB + 1)

    assert await violated(db, obj_in) == "ck_attachments_image_size"


async def test_a_comment_is_capped_at_3072_bytes(db, chat_id, user):
    await attachment_repository.create(db, obj_in=row(chat_id, user.id, comment="a" * 3072))

    obj_in = row(chat_id, user.id, comment="a" * 3073)

    assert await violated(db, obj_in) == "ck_attachments_comment_size"


async def test_a_bound_row_without_sent_at_is_refused(db, chat_id, user, add_message):
    seq = await add_message(chat_id, user.id)

    assert (
        await violated(db, row(chat_id, user.id, message_seq=seq)) == "ck_attachments_bound_is_sent"
    )


async def test_deleting_a_message_keeps_the_attachment_unbound_and_sent(
    db, chat_id, user, add_message
):
    seq = await add_message(chat_id, user.id)
    attachment = await attachment_repository.create(
        db, obj_in=row(chat_id, user.id, message_seq=seq, sent_at=func.now())
    )
    attachment_id = attachment.id
    await db.commit()
    db.expire_all()
    sent_at = await db.scalar(select(Attachment.sent_at).where(Attachment.id == attachment_id))
    message = await message_repository.get_for_update(db, chat_id=chat_id, seq=seq)

    await message_repository.remove(db, id=message.id)
    await db.commit()
    db.expire_all()

    kept = await db.scalar(select(Attachment).where(Attachment.id == attachment_id))
    assert (kept.message_seq, kept.chat_id, kept.sent_at) == (None, chat_id, sent_at)


async def test_deleting_the_uploader_keeps_the_attachment_without_an_uploader(db, chat_id, user):
    attachment_id = (await attachment_repository.create(db, obj_in=row(chat_id, user.id))).id
    await db.commit()

    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()
    db.expire_all()

    kept = await db.scalar(select(Attachment).where(Attachment.id == attachment_id))
    assert kept.uploader_id is None


async def test_deleting_the_chat_deletes_its_attachments(db, chat_id, user):
    await attachment_repository.create(db, obj_in=row(chat_id, user.id))
    await db.commit()

    await db.execute(delete(Chat).where(Chat.id == chat_id))
    await db.commit()

    remaining = await db.scalar(
        select(func.count()).select_from(Attachment).where(Attachment.chat_id == chat_id)
    )
    assert remaining == 0


EXISTING_KEYS_BATCH = 64


@contextmanager
def selects(db_engine):
    statements: list[str] = []

    def record(conn, cursor, statement, *args):
        if statement.startswith("SELECT"):
            statements.append(statement)

    event.listen(db_engine.sync_engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(db_engine.sync_engine, "before_cursor_execute", record)


async def test_no_keys_run_no_statement(db, db_engine):
    with selects(db_engine) as statements:
        assert await attachment_repository.existing_keys(db, keys=[]) == set()

    assert statements == []


@pytest.mark.parametrize(
    ("unique", "batches"),
    [
        (1, 1),
        (EXISTING_KEYS_BATCH, 1),
        (EXISTING_KEYS_BATCH + 1, 2),
        (EXISTING_KEYS_BATCH * 2 + 1, 3),
    ],
)
async def test_keys_run_one_statement_per_full_batch(db, db_engine, unique, batches):
    keys = [uuid.uuid4() for _ in range(unique)]

    with selects(db_engine) as statements:
        assert await attachment_repository.existing_keys(db, keys=keys) == set()

    assert len(statements) == batches


async def test_duplicates_share_a_slot_and_a_statement(db, db_engine):
    keys = [uuid.uuid4() for _ in range(EXISTING_KEYS_BATCH)]

    with selects(db_engine) as statements:
        await attachment_repository.existing_keys(db, keys=[*keys, *keys[:5]])

    assert len(statements) == 1


async def test_known_keys_from_every_batch_are_returned_and_absent_ones_are_not(db, chat_id, user):
    first, second, third = (uuid.uuid4() for _ in range(3))
    for key in (first, second, third):
        await attachment_repository.create(
            db, obj_in=row(chat_id, user.id, storage_key=key, sent_at=func.now())
        )
    absent = [uuid.uuid4() for _ in range(EXISTING_KEYS_BATCH)]
    keys = [first, *absent, second, *absent[:3], third]

    assert await attachment_repository.existing_keys(db, keys=keys) == {first, second, third}
