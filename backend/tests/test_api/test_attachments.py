import uuid

import pytest_asyncio
from sqlalchemy import select

from app.models.attachment import Attachment
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository

MESSAGES_URL = "/api/v1/chats/{chat_id}/messages"


def send_body(attachment_id: int | None = None, comment: str | None = None) -> dict:
    body: dict = {"text": "here", "client_msg_id": str(uuid.uuid4())}
    if attachment_id is not None:
        body["attachment_id"] = attachment_id
        body["comment"] = comment
    return body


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


async def test_a_sent_upload_is_bound_and_rides_the_201_the_event_and_history(
    db, signed_in_client, upload, chat_id, add_message, user, monkeypatch
):
    older = await add_message(chat_id, user.id, "older")
    uploaded = (await upload(signed_in_client, chat_id)).json()
    published: list[object] = []
    monkeypatch.setattr(hub, "publish", lambda topic, event: published.append(event))
    url = MESSAGES_URL.format(chat_id=chat_id)

    response = await signed_in_client.post(url, json=send_body(uploaded["id"], comment="latest"))

    expected = {**uploaded, "comment": "latest"}
    assert response.status_code == 201
    assert response.json()["attachment"] == expected
    assert published[0].message.attachment.model_dump() == expected
    row = await db.scalar(select(Attachment).where(Attachment.id == uploaded["id"]))
    assert (row.message_seq, row.sent_at is not None) == (response.json()["seq"], True)
    items = (await signed_in_client.get(url)).json()["items"]
    assert [(item["seq"], item["attachment"]) for item in items] == [
        (older, None),
        (response.json()["seq"], expected),
    ]
