import logging
import pathlib
import uuid

from sqlalchemy import select

from app.models.attachment import Attachment
from tests.test_api.test_room_membership import ROOMS_URL, make_room

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


async def send_with_file(client, upload, chat_id: int, name: str, data: bytes, content_type: str):
    uploaded = (
        await upload(client, chat_id, name=name, data=data, content_type=content_type)
    ).json()
    sent = await client.post(
        f"/api/v1/chats/{chat_id}/messages",
        json={
            "text": name,
            "client_msg_id": str(uuid.uuid4()),
            "attachment_id": uploaded["id"],
        },
    )
    assert sent.status_code == 201
    return uploaded["id"], sent.json()["seq"]


async def keys_of(db, chat_id: int) -> set[uuid.UUID]:
    rows = await db.scalars(select(Attachment.storage_key).where(Attachment.chat_id == chat_id))
    return set(rows)


async def room_with_files(db, client, upload, name: str):
    chat_id = await make_room(client, name)
    await send_with_file(client, upload, chat_id, "photo.png", PNG, "image/png")
    await send_with_file(client, upload, chat_id, "report.pdf", b"%PDF", "application/pdf")
    await upload(client, chat_id, name="draft.txt", data=b"unsent")
    return chat_id


async def test_deleting_a_room_removes_its_attachment_rows_and_blobs_and_spares_other_rooms(
    db, signed_in_client, upload, upload_dir
):
    chat_id = await room_with_files(db, signed_in_client, upload, "general")
    other_id = await room_with_files(db, signed_in_client, upload, "other")
    doomed, kept = await keys_of(db, chat_id), await keys_of(db, other_id)
    assert len(doomed) == len(kept) == 3
    assert {path.name for path in upload_dir.iterdir()} == {str(key) for key in doomed | kept}

    response = await signed_in_client.delete(f"{ROOMS_URL}{chat_id}")

    assert response.status_code == 204
    assert await keys_of(db, chat_id) == set()
    assert await keys_of(db, other_id) == kept
    assert {path.name for path in upload_dir.iterdir()} == {str(key) for key in kept}


async def test_a_blob_that_fails_to_unlink_is_logged_and_the_others_are_still_removed(
    db, signed_in_client, upload, upload_dir, monkeypatch, caplog
):
    chat_id = await room_with_files(db, signed_in_client, upload, "general")
    keys = sorted(await keys_of(db, chat_id), key=str)
    stuck = str(keys[0])
    unlink = pathlib.Path.unlink

    def flaky(self, *args, **kwargs):
        if self.name == stuck:
            raise PermissionError("locked")
        return unlink(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "unlink", flaky)

    with caplog.at_level(logging.WARNING):
        response = await signed_in_client.delete(f"{ROOMS_URL}{chat_id}")

    assert response.status_code == 204
    assert stuck in caplog.text
    assert await keys_of(db, chat_id) == set()
    assert [path.name for path in upload_dir.iterdir()] == [stuck]
