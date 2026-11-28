import pytest_asyncio
from sqlalchemy import select

from app.models.attachment import Attachment
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository


@pytest_asyncio.fixture(loop_scope="session")
async def chat_id(db, user):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat.id, "user_id": user.id, "role": "member"}
    )
    await db.commit()
    return chat.id


async def test_a_member_uploads_a_file_stored_under_a_random_key_as_an_unsent_row(
    db, signed_in_client, upload, upload_dir, chat_id
):
    response = await upload(signed_in_client, chat_id)

    assert response.status_code == 201
    body = response.json()
    assert (body["original_name"], body["size"], body["mime"], body["comment"]) == (
        "notes.txt",
        5,
        "application/octet-stream",
        None,
    )
    row = await db.scalar(select(Attachment).where(Attachment.id == body["id"]))
    assert (row.message_seq, row.sent_at) == (None, None)
    assert [path.name for path in upload_dir.iterdir()] == [str(row.storage_key)]
    assert (upload_dir / str(row.storage_key)).read_bytes() == b"hello"


async def test_a_non_member_upload_is_refused_and_leaves_no_file(
    bob_client, upload, upload_dir, chat_id
):
    response = await upload(bob_client, chat_id)

    assert response.status_code == 403
    assert list(upload_dir.iterdir()) == []


async def test_an_upload_to_an_unknown_chat_is_refused_and_leaves_no_file(
    signed_in_client, upload, upload_dir
):
    response = await upload(signed_in_client, 999999)

    assert (response.status_code, response.json()["detail"]) == (404, "Chat not found")
    assert list(upload_dir.iterdir()) == []
