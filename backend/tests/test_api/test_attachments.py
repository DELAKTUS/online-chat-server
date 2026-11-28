import logging
import shutil
import struct
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import delete, func, select

from app.core.config import settings
from app.models.attachment import Attachment
from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.message import Message
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository

MESSAGES_URL = "/api/v1/chats/{chat_id}/messages"
FILE_URL = "/api/v1/attachments/{attachment_id}/file"
ATTACHMENT_URL = "/api/v1/attachments/{attachment_id}"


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


async def test_an_upload_keeps_its_blob_when_commit_acknowledgment_is_lost(
    db, signed_in_client, upload, upload_dir, chat_id, monkeypatch
):
    commit = db.commit

    async def commit_then_disconnect():
        await commit()
        raise ConnectionError("Commit acknowledgment lost")

    monkeypatch.setattr(db, "commit", commit_then_disconnect)
    with pytest.raises(ConnectionError, match="Commit acknowledgment lost"):
        await upload(signed_in_client, chat_id)

    storage_key = await db.scalar(
        select(Attachment.storage_key).where(Attachment.chat_id == chat_id)
    )
    assert storage_key is not None
    assert (upload_dir / str(storage_key)).read_bytes() == b"hello"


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


@pytest_asyncio.fixture(loop_scope="session")
async def shared_chats(db, user, bob):
    ids = []
    for _ in range(2):
        chat = await chat_repository.create(db, obj_in={"kind": "room"})
        for member in (user, bob):
            await chat_member_repository.create(
                db, obj_in={"chat_id": chat.id, "user_id": member.id, "role": "member"}
            )
        ids.append(chat.id)
    await db.commit()
    return ids


async def chat_state(db, chat_id: int) -> tuple[int, int]:
    last_seq = await db.scalar(select(Chat.last_seq).where(Chat.id == chat_id))
    count = await db.scalar(
        select(func.count()).select_from(Message).where(Message.chat_id == chat_id)
    )
    return last_seq, count


async def test_an_unknown_attachment_answers_404_and_leaves_no_seq_gap(
    db, signed_in_client, shared_chats
):
    chat_id = shared_chats[0]
    before = await chat_state(db, chat_id)

    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=send_body(999999)
    )

    assert (response.status_code, response.json()["detail"]) == (404, "Attachment not found")
    assert await chat_state(db, chat_id) == before


async def test_another_members_upload_answers_404_and_leaves_no_seq_gap(
    db, signed_in_client, bob_client, upload, shared_chats
):
    chat_id = shared_chats[0]
    bobs = (await upload(bob_client, chat_id)).json()
    before = await chat_state(db, chat_id)

    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=send_body(bobs["id"])
    )

    assert (response.status_code, response.json()["detail"]) == (404, "Attachment not found")
    assert await chat_state(db, chat_id) == before


async def test_an_upload_from_another_chat_answers_404_and_leaves_no_seq_gap(
    db, signed_in_client, upload, shared_chats
):
    chat_a, chat_b = shared_chats
    uploaded = (await upload(signed_in_client, chat_a)).json()
    before = await chat_state(db, chat_b)

    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_b), json=send_body(uploaded["id"])
    )

    assert (response.status_code, response.json()["detail"]) == (404, "Attachment not found")
    assert await chat_state(db, chat_b) == before


async def test_an_attachment_already_sent_answers_409_and_stays_on_its_first_message(
    db, signed_in_client, upload, shared_chats
):
    chat_id = shared_chats[0]
    url = MESSAGES_URL.format(chat_id=chat_id)
    uploaded = (await upload(signed_in_client, chat_id)).json()
    first = await signed_in_client.post(url, json=send_body(uploaded["id"]))
    before = await chat_state(db, chat_id)

    second = await signed_in_client.post(url, json=send_body(uploaded["id"]))

    assert (second.status_code, second.json()["detail"]) == (409, "Attachment already sent")
    assert await chat_state(db, chat_id) == before
    row = await db.scalar(select(Attachment).where(Attachment.id == uploaded["id"]))
    assert row.message_seq == first.json()["seq"]


async def test_a_retry_of_the_same_send_binds_the_attachment_to_one_message(
    db, signed_in_client, upload, shared_chats
):
    chat_id = shared_chats[0]
    url = MESSAGES_URL.format(chat_id=chat_id)
    uploaded = (await upload(signed_in_client, chat_id)).json()
    body = send_body(uploaded["id"])

    first = await signed_in_client.post(url, json=body)
    retry = await signed_in_client.post(url, json=body)

    assert (first.status_code, retry.status_code) == (201, 409)
    bound = await db.scalar(
        select(func.count()).select_from(Attachment).where(Attachment.message_seq.is_not(None))
    )
    assert bound == 1
    assert (await chat_state(db, chat_id))[1] == 1


async def test_an_attachment_of_a_deleted_message_cannot_be_sent_again(
    db, signed_in_client, upload, shared_chats
):
    chat_id = shared_chats[0]
    url = MESSAGES_URL.format(chat_id=chat_id)
    uploaded = (await upload(signed_in_client, chat_id)).json()
    first = await signed_in_client.post(url, json=send_body(uploaded["id"]))
    await signed_in_client.delete(f"{url}/{first.json()['seq']}")

    again = await signed_in_client.post(url, json=send_body(uploaded["id"]))

    assert (again.status_code, again.json()["detail"]) == (409, "Attachment already sent")


async def send_upload(client, upload, chat_id: int, **file) -> int:
    uploaded = (await upload(client, chat_id, **file)).json()
    response = await client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=send_body(uploaded["id"])
    )
    assert response.status_code == 201
    return uploaded["id"]


async def test_a_member_downloads_a_sent_file_with_the_disposition_nosniff_and_no_cache_headers(
    signed_in_client, bob_client, upload, shared_chats
):
    attachment_id = await send_upload(signed_in_client, upload, shared_chats[0])

    response = await bob_client.get(FILE_URL.format(attachment_id=attachment_id))

    assert response.status_code == 200
    assert response.content == b"hello"
    assert response.headers["content-disposition"] == "attachment; filename*=UTF-8''notes.txt"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "private, no-cache"


async def test_an_unknown_attachment_download_answers_404(signed_in_client):
    response = await signed_in_client.get(FILE_URL.format(attachment_id=999999))

    assert (response.status_code, response.json()["detail"]) == (404, "Attachment not found")


async def test_an_unsent_upload_download_answers_404_even_for_its_uploader(
    signed_in_client, upload, shared_chats
):
    uploaded = (await upload(signed_in_client, shared_chats[0])).json()

    response = await signed_in_client.get(FILE_URL.format(attachment_id=uploaded["id"]))

    assert response.status_code == 404


async def test_a_non_member_download_answers_403(
    signed_in_client, carol_client, upload, shared_chats
):
    attachment_id = await send_upload(signed_in_client, upload, shared_chats[0])

    response = await carol_client.get(FILE_URL.format(attachment_id=attachment_id))

    assert (response.status_code, response.json()["detail"]) == (
        403,
        "You are not a member of this chat",
    )


async def test_a_member_who_joined_after_the_send_downloads_the_file(
    signed_in_client, bob_client, upload
):
    room = await signed_in_client.post(
        "/api/v1/rooms/", json={"name": "late", "visibility": "public"}
    )
    chat_id = room.json()["chat_id"]
    attachment_id = await send_upload(signed_in_client, upload, chat_id)
    assert (await bob_client.get(FILE_URL.format(attachment_id=attachment_id))).status_code == 403

    await bob_client.post(f"/api/v1/rooms/{chat_id}/join")

    response = await bob_client.get(FILE_URL.format(attachment_id=attachment_id))
    assert (response.status_code, response.content) == (200, b"hello")


async def test_a_blob_missing_from_disk_answers_404(
    signed_in_client, upload, upload_dir, shared_chats
):
    attachment_id = await send_upload(signed_in_client, upload, shared_chats[0])
    [blob] = upload_dir.iterdir()
    blob.unlink()

    response = await signed_in_client.get(FILE_URL.format(attachment_id=attachment_id))

    assert (response.status_code, response.json()["detail"]) == (404, "Attachment not found")


PAD = b"\0" * 64
INLINE_UPLOADS = [
    ("a.png", b"\x89PNG\r\n\x1a\n" + PAD, "image/png"),
    ("a.jpg", b"\xff\xd8\xff\xe0" + PAD, "image/jpeg"),
    ("a.gif", b"GIF89a" + PAD, "image/gif"),
    ("a.webp", b"RIFF\0\0\0\0WEBP" + PAD, "image/webp"),
]
DOWNLOAD_ONLY_UPLOADS = [
    ("a.bmp", b"BM" + b"\0" * 12 + struct.pack("<I", 40) + PAD, "image/bmp"),
    ("a.tif", b"II*\0" + PAD, "image/tiff"),
    ("a.ico", b"\0\0\1\0\1\0" + PAD, "image/x-icon"),
    ("a.heic", struct.pack(">I", 24) + b"ftypheic\0\0\0\0mif1heic", "image/heic"),
    ("a.avif", struct.pack(">I", 24) + b"ftypavif\0\0\0\0mif1avif", "image/avif"),
    ("logo.svg", b"<svg/>", "image/svg+xml"),
]


async def upload_with_raw_name(client, chat_id: int, filename: str):
    body = (
        f'--B\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'
        f'--B\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: text/plain\r\n\r\nhi\r\n--B--\r\n"
    ).encode()
    return await client.post(
        "/api/v1/attachments",
        content=body,
        headers={"content-type": "multipart/form-data; boundary=B"},
    )


async def attachment_count(db) -> int:
    return await db.scalar(select(func.count()).select_from(Attachment))


@pytest.mark.parametrize(
    ("name", "data", "mime", "disposition"),
    [pytest.param(*row, "inline", id=row[0]) for row in INLINE_UPLOADS]
    + [pytest.param(*row, "attachment", id=row[0]) for row in DOWNLOAD_ONLY_UPLOADS],
)
async def test_the_stored_type_follows_the_bytes_and_only_four_raster_types_are_inline(
    signed_in_client, upload, chat_id, name, data, mime, disposition
):
    attachment_id = await send_upload(
        signed_in_client,
        upload,
        chat_id,
        name=name,
        data=data,
        content_type="application/octet-stream",
    )

    response = await signed_in_client.get(FILE_URL.format(attachment_id=attachment_id))

    assert response.headers["content-type"] == mime
    assert response.headers["content-disposition"].startswith(f"{disposition}; filename*=UTF-8''")


async def test_an_image_of_exactly_three_mib_is_stored_as_png(signed_in_client, upload, chat_id):
    data = b"\x89PNG\r\n\x1a\n" + b"\0" * (3145728 - 8)

    uploaded = await upload(signed_in_client, chat_id, "edge.png", data, "image/png")

    assert (uploaded.status_code, uploaded.json()["mime"], uploaded.json()["size"]) == (
        201,
        "image/png",
        3145728,
    )


async def test_an_image_over_three_mib_answers_413_and_leaves_no_blob_and_no_row(
    db, signed_in_client, upload, upload_dir, chat_id
):
    data = b"\x89PNG\r\n\x1a\n" + b"\0" * (3145729 - 8)

    response = await upload(signed_in_client, chat_id, "big.png", data, "image/png")

    assert (response.status_code, response.json()["detail"]) == (
        413,
        "big.png is an image larger than 3 MB",
    )
    assert not any(upload_dir.iterdir())
    assert await attachment_count(db) == 0


async def test_a_file_over_the_file_limit_answers_413_and_leaves_no_blob_and_no_row(
    db, signed_in_client, upload, upload_dir, chat_id, monkeypatch
):
    monkeypatch.setattr(settings, "MAX_FILE_BYTES", 1024)

    response = await upload(signed_in_client, chat_id, "huge.bin", b"a" * 1025)

    assert (response.status_code, response.json()["detail"]) == (
        413,
        "huge.bin is larger than 20 MB",
    )
    assert not any(upload_dir.iterdir())
    assert await attachment_count(db) == 0


async def test_html_declared_as_png_is_stored_as_octet_stream_and_downloaded_as_attachment(
    signed_in_client, upload, chat_id
):
    attachment_id = await send_upload(
        signed_in_client,
        upload,
        chat_id,
        name="page.html",
        data=b"<html><script>alert(1)</script></html>",
        content_type="image/png",
    )

    response = await signed_in_client.get(FILE_URL.format(attachment_id=attachment_id))

    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["content-disposition"].startswith("attachment;")


async def test_an_empty_file_is_accepted_with_size_zero(signed_in_client, upload, chat_id):
    response = await upload(signed_in_client, chat_id, "empty.txt", b"")

    assert (response.status_code, response.json()["size"]) == (201, 0)


async def test_a_name_with_path_parts_and_control_characters_is_stored_cleaned(
    signed_in_client, chat_id
):
    response = await upload_with_raw_name(signed_in_client, chat_id, "../evil\t.txt")

    assert (response.status_code, response.json()["original_name"]) == (201, "evil.txt")


async def test_a_non_ascii_name_with_spaces_quotes_and_semicolons_downloads_percent_encoded(
    signed_in_client, bob_client, upload, shared_chats
):
    chat_id = shared_chats[0]
    uploaded = (
        await upload_with_raw_name(signed_in_client, chat_id, 'résumé 1;\\"x\\".pdf')
    ).json()
    await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=send_body(uploaded["id"])
    )

    response = await bob_client.get(FILE_URL.format(attachment_id=uploaded["id"]))

    assert uploaded["original_name"] == 'résumé 1;"x".pdf'
    assert (
        response.headers["content-disposition"]
        == "attachment; filename*=UTF-8''r%C3%A9sum%C3%A9%201%3B%22x%22.pdf"
    )


async def test_the_uploader_discards_an_unsent_upload_and_its_blob(
    db, signed_in_client, upload, upload_dir, chat_id
):
    uploaded = (await upload(signed_in_client, chat_id)).json()

    response = await signed_in_client.delete(ATTACHMENT_URL.format(attachment_id=uploaded["id"]))

    assert response.status_code == 204
    assert await db.scalar(select(Attachment).where(Attachment.id == uploaded["id"])) is None
    assert list(upload_dir.iterdir()) == []


async def test_another_users_discard_answers_404_and_keeps_row_and_blob(
    db, bob_client, signed_in_client, upload, upload_dir, shared_chats
):
    alices = (await upload(signed_in_client, shared_chats[0])).json()

    response = await bob_client.delete(ATTACHMENT_URL.format(attachment_id=alices["id"]))

    assert (response.status_code, response.json()["detail"]) == (404, "Attachment not found")
    assert await db.scalar(select(Attachment).where(Attachment.id == alices["id"])) is not None
    assert len(list(upload_dir.iterdir())) == 1


async def test_discarding_an_unknown_attachment_answers_404(signed_in_client):
    response = await signed_in_client.delete(ATTACHMENT_URL.format(attachment_id=999999))

    assert (response.status_code, response.json()["detail"]) == (404, "Attachment not found")


async def test_discarding_a_sent_attachment_answers_409_and_keeps_row_and_blob(
    db, signed_in_client, upload, upload_dir, chat_id
):
    uploaded = (await upload(signed_in_client, chat_id)).json()
    await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=send_body(uploaded["id"])
    )

    response = await signed_in_client.delete(ATTACHMENT_URL.format(attachment_id=uploaded["id"]))

    assert (response.status_code, response.json()["detail"]) == (409, "Attachment already sent")
    assert await db.scalar(select(Attachment).where(Attachment.id == uploaded["id"])) is not None
    assert len(list(upload_dir.iterdir())) == 1


async def test_an_uploader_who_left_the_room_still_discards_their_unsent_upload(
    db, signed_in_client, upload, upload_dir, chat_id, user
):
    uploaded = (await upload(signed_in_client, chat_id)).json()
    await db.execute(
        delete(ChatMember).where(ChatMember.chat_id == chat_id, ChatMember.user_id == user.id)
    )
    await db.commit()

    response = await signed_in_client.delete(ATTACHMENT_URL.format(attachment_id=uploaded["id"]))

    assert response.status_code == 204
    assert list(upload_dir.iterdir()) == []


async def test_a_blob_that_cannot_be_removed_is_logged_and_the_discard_still_answers_204(
    db, signed_in_client, upload, upload_dir, chat_id, caplog
):
    uploaded = (await upload(signed_in_client, chat_id)).json()
    row = await db.scalar(select(Attachment).where(Attachment.id == uploaded["id"]))
    key = str(row.storage_key)
    blob = upload_dir / key
    blob.unlink()
    blob.mkdir()
    (blob / "inside").write_bytes(b"x")

    with caplog.at_level(logging.WARNING):
        response = await signed_in_client.delete(
            ATTACHMENT_URL.format(attachment_id=uploaded["id"])
        )

    assert response.status_code == 204
    assert await db.scalar(select(Attachment).where(Attachment.id == uploaded["id"])) is None
    assert key in caplog.text
    shutil.rmtree(blob)
