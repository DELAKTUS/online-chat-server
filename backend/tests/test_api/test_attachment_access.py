import pytest_asyncio
from sqlalchemy import select

from app.models.attachment import Attachment
from app.realtime.hub import hub
from app.schemas.events import MessageDeleted

ROOMS_URL = "/api/v1/rooms/"
FILE_URL = "/api/v1/attachments/{attachment_id}/file"


@pytest_asyncio.fixture(loop_scope="session")
async def shared(signed_in_client, bob_client, upload):
    room = await signed_in_client.post(ROOMS_URL, json={"name": "files", "visibility": "public"})
    chat_id = room.json()["chat_id"]
    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")
    uploaded = (await upload(bob_client, chat_id, name="report.pdf", data=b"%PDF")).json()
    url = f"/api/v1/chats/{chat_id}/messages"
    sent = await bob_client.post(
        url,
        json={
            "text": "report",
            "client_msg_id": "6f1d1b0e-0000-4000-8000-000000000001",
            "attachment_id": uploaded["id"],
            "comment": "draft",
        },
    )
    assert sent.status_code == 201
    return chat_id, uploaded["id"], f"{url}/{sent.json()['seq']}"


async def test_deleting_the_message_keeps_the_row_and_blob_and_hides_the_file_from_everyone(
    db, signed_in_client, bob_client, upload_dir, shared, monkeypatch
):
    _, attachment_id, message_url = shared
    file_url = FILE_URL.format(attachment_id=attachment_id)
    assert (await signed_in_client.get(file_url)).status_code == 200
    published: list[object] = []
    monkeypatch.setattr(hub, "publish", lambda topic, event: published.append(event))

    deleted = await bob_client.delete(message_url)

    assert deleted.status_code == 204
    assert isinstance(published[0], MessageDeleted)
    row = await db.scalar(select(Attachment).where(Attachment.id == attachment_id))
    assert (row.message_seq, row.sent_at is not None) == (None, True)
    assert (upload_dir / str(row.storage_key)).read_bytes() == b"%PDF"
    for client in (signed_in_client, bob_client):
        assert (await client.get(file_url)).status_code == 404


async def test_an_uploader_who_left_loses_download_edit_and_delete_while_others_keep_the_file(
    db, signed_in_client, bob_client, upload_dir, shared
):
    chat_id, attachment_id, message_url = shared
    file_url = FILE_URL.format(attachment_id=attachment_id)
    before = await db.scalar(select(Attachment).where(Attachment.id == attachment_id))
    blobs = sorted(path.name for path in upload_dir.iterdir())

    assert (await bob_client.post(f"{ROOMS_URL}{chat_id}/leave")).status_code == 204

    assert (await bob_client.get(file_url)).status_code == 403
    assert (await bob_client.patch(message_url, json={"text": "edited"})).status_code == 403
    assert (await bob_client.delete(message_url)).status_code == 403
    assert (await signed_in_client.get(file_url)).status_code == 200
    after = await db.scalar(select(Attachment).where(Attachment.id == attachment_id))
    assert (after.message_seq, after.sent_at) == (before.message_seq, before.sent_at)
    assert sorted(path.name for path in upload_dir.iterdir()) == blobs


async def test_an_uploader_who_rejoins_downloads_the_file_again(bob_client, shared):
    chat_id, attachment_id, _ = shared
    file_url = FILE_URL.format(attachment_id=attachment_id)
    await bob_client.post(f"{ROOMS_URL}{chat_id}/leave")
    assert (await bob_client.get(file_url)).status_code == 403

    await bob_client.post(f"{ROOMS_URL}{chat_id}/join")

    assert (await bob_client.get(file_url)).status_code == 200


async def test_a_user_who_never_joined_gets_403_on_the_file(carol_client, shared):
    _, attachment_id, _ = shared

    response = await carol_client.get(FILE_URL.format(attachment_id=attachment_id))

    assert response.status_code == 403


async def test_a_banned_uploader_is_refused_a_ranged_download_while_a_member_gets_the_bytes(
    signed_in_client, bob, bob_client, carol_client, shared
):
    chat_id, attachment_id, _ = shared
    file_url = FILE_URL.format(attachment_id=attachment_id)
    await carol_client.post(f"{ROOMS_URL}{chat_id}/join")
    ranged = {"Range": "bytes=0-3"}

    banned = await signed_in_client.delete(f"{ROOMS_URL}{chat_id}/members/{bob.id}?cause=banned")

    assert banned.status_code == 204
    refused = await bob_client.get(file_url, headers=ranged)
    assert (refused.status_code, refused.json()) == (
        403,
        {"detail": "You are not a member of this chat"},
    )
    served = await carol_client.get(file_url, headers=ranged)
    assert (served.status_code, served.content) == (206, b"%PDF")
