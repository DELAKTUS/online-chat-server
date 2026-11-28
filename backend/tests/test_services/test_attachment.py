import io
import logging
import struct
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select, update

from app.models.attachment import Attachment
from app.repositories.attachment import attachment_repository
from app.repositories.chat import chat_repository
from app.services.attachment import (
    UploadTooLarge,
    attachment_service,
    clean_name,
    sniff_image,
    store_blob,
)

PNG = b"\x89PNG\r\n\x1a\n"
IMAGE_MAX = 3145728
FILE_MAX = 20971520
CHUNK = 65536


def ftyp(major: bytes, *compatible: bytes) -> bytes:
    body = b"ftyp" + major + b"\0\0\0\0" + b"".join(compatible)
    return struct.pack(">I", len(body) + 4) + body


def bmp(dib_size: int) -> bytes:
    return b"BM" + b"\0" * 12 + struct.pack("<I", dib_size) + b"\0" * 8


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (PNG + b"\0" * 8, "image/png"),
        (b"\xff\xd8\xff\xe0\0\x10JFIF", "image/jpeg"),
        (b"GIF87a\1\0\1\0", "image/gif"),
        (b"GIF89a\1\0\1\0", "image/gif"),
        (b"RIFF\0\0\0\0WEBPVP8 ", "image/webp"),
        (b"RIFF\0\0\0\0WAVEfmt ", None),
        (b"II*\0\x08\0\0\0", "image/tiff"),
        (b"MM\0*\0\0\0\x08", "image/tiff"),
        (b"\0\0\1\0\1\0\x10\x10", "image/x-icon"),
        (b"\0\0\1\0\0\0\x10\x10", None),
        (b"\0\0\1\0", None),
        (ftyp(b"heic", b"mif1", b"heic"), "image/heic"),
        (ftyp(b"isom", b"mif1"), "image/heic"),
        (ftyp(b"avif", b"mif1", b"avif"), "image/avif"),
        (ftyp(b"mp42", b"isom", b"mp42"), None),
        (b"BMW,Audi\nBMW,Mini\n", None),
        (b"BM", None),
        (b"%PDF-1.7", None),
        (b"", None),
    ],
)
def test_the_first_bytes_decide_the_image_type(head, expected):
    assert sniff_image(head, "file", None) == expected


@pytest.mark.parametrize("dib_size", [12, 40, 52, 56, 64, 108, 124])
def test_a_bmp_is_recognised_by_its_dib_header_size(dib_size):
    assert sniff_image(bmp(dib_size), "file", None) == "image/bmp"


def test_two_bytes_of_bm_without_a_dib_header_size_are_not_a_bmp():
    assert sniff_image(bmp(41), "file", None) is None


@pytest.mark.parametrize(
    ("head", "name", "declared", "expected"),
    [
        (b"<svg/>", "a.SVG", None, "image/svg+xml"),
        (b"<svg/>", "a.txt", "image/svg+xml", "image/svg+xml"),
        (b"<html></html>", "a.html", "image/png", None),
        (b"hello", "a.png", "image/png", None),
        (PNG + b"\0" * 8, "a.txt", "image/jpeg", "image/png"),
    ],
)
def test_the_name_and_the_declared_type_only_ever_make_an_svg(head, name, declared, expected):
    assert sniff_image(head, name, declared) == expected


def store(data: bytes, dest: Path, name: str = "f.bin", declared: str | None = None):
    return store_blob(
        io.BytesIO(data), dest, name=name, declared=declared, file_max=FILE_MAX, image_max=IMAGE_MAX
    )


def png(size: int) -> bytes:
    return PNG + b"\0" * (size - len(PNG))


def test_a_declared_image_type_never_makes_other_bytes_an_image(tmp_path):
    assert store(b"<html></html>", tmp_path / "blob", "a.png", "image/png") == (
        "application/octet-stream",
        13,
    )


def test_an_image_of_exactly_three_mib_is_stored_unchanged(tmp_path):
    data = png(IMAGE_MAX)

    assert store(data, tmp_path / "blob") == ("image/png", IMAGE_MAX)
    assert (tmp_path / "blob").read_bytes() == data


def test_an_image_one_byte_over_three_mib_is_refused_and_leaves_nothing(tmp_path):
    with pytest.raises(UploadTooLarge) as refused:
        store(png(3145729), tmp_path / "blob")

    assert refused.value.is_image is True
    assert not (tmp_path / "blob").exists()


def test_a_text_file_over_three_mib_is_stored_as_octet_stream(tmp_path):
    data = b"a" * 3145729

    assert store(data, tmp_path / "blob") == ("application/octet-stream", 3145729)
    assert (tmp_path / "blob").read_bytes() == data


def test_a_file_of_exactly_twenty_mib_is_stored(tmp_path):
    assert store(b"a" * FILE_MAX, tmp_path / "blob") == ("application/octet-stream", FILE_MAX)
    assert (tmp_path / "blob").stat().st_size == FILE_MAX


def test_a_file_one_byte_over_twenty_mib_is_refused_and_leaves_nothing(tmp_path):
    with pytest.raises(UploadTooLarge) as refused:
        store(b"a" * 20971521, tmp_path / "blob")

    assert refused.value.is_image is False
    assert not (tmp_path / "blob").exists()


def test_an_empty_file_is_stored_with_size_zero(tmp_path):
    assert store(b"", tmp_path / "blob") == ("application/octet-stream", 0)
    assert (tmp_path / "blob").read_bytes() == b""


def test_a_refused_copy_reads_at_most_one_chunk_past_the_limit(tmp_path):
    limit = 3 * CHUNK
    source = io.BytesIO(b"a" * (10 * CHUNK))

    with pytest.raises(UploadTooLarge):
        store_blob(
            source, tmp_path / "blob", name="f.bin", declared=None, file_max=limit, image_max=limit
        )

    assert source.tell() <= limit + CHUNK


def test_an_existing_blob_is_never_overwritten(tmp_path):
    dest = tmp_path / "blob"
    dest.write_bytes(b"keep")

    with pytest.raises(FileExistsError):
        store(b"new", dest)

    assert dest.read_bytes() == b"keep"


def test_a_source_that_fails_midway_leaves_no_blob(tmp_path):
    class Failing(io.BytesIO):
        def read(self, size=-1):
            if self.tell() >= CHUNK:
                raise OSError("connection lost")
            return super().read(size)

    with pytest.raises(OSError, match="connection lost"):
        store_blob(
            Failing(b"a" * (3 * CHUNK)),
            tmp_path / "blob",
            name="f.bin",
            declared=None,
            file_max=FILE_MAX,
            image_max=IMAGE_MAX,
        )

    assert not (tmp_path / "blob").exists()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\me\\report.pdf", "report.pdf"),
        ("a\nb\tc\x7f.txt", "abc.txt"),
        ("é" * 300, "é" * 255),
        (None, "file"),
        ("", "file"),
        ("/", "file"),
        ("\n\t", "file"),
        ('résumé 1;"x".pdf', 'résumé 1;"x".pdf'),
        ("100%22.txt", "100%22.txt"),
    ],
)
def test_a_name_loses_path_parts_and_control_characters_and_nothing_else(name, expected):
    assert clean_name(name) == expected


async def add_attachment(
    db, chat_id: int, user_id: int, upload_dir: Path, *, age_hours: int, sent: bool
) -> uuid.UUID:
    key = uuid.uuid4()
    attachment = await attachment_repository.create(
        db,
        obj_in={
            "chat_id": chat_id,
            "uploader_id": user_id,
            "storage_key": key,
            "original_name": "notes.txt",
            "size": 5,
            "mime": "application/octet-stream",
            "sent_at": func.now() if sent else None,
        },
    )
    await db.execute(
        update(Attachment)
        .where(Attachment.id == attachment.id)
        .values(created_at=func.now() - timedelta(hours=age_hours))
    )
    await db.commit()
    (upload_dir / str(key)).write_bytes(b"hello")
    return key


async def row_keys(db) -> set[uuid.UUID]:
    return set(await db.scalars(select(Attachment.storage_key)))


async def test_the_sweep_removes_stale_unsent_uploads_and_orphan_blobs_and_nothing_else(
    db, user, upload_dir, add_message
):
    chat_id = (await chat_repository.create(db, obj_in={"kind": "room"})).id
    stale = await add_attachment(db, chat_id, user.id, upload_dir, age_hours=25, sent=False)
    fresh = await add_attachment(db, chat_id, user.id, upload_dir, age_hours=23, sent=False)
    sent = await add_attachment(db, chat_id, user.id, upload_dir, age_hours=48, sent=True)
    seq = await add_message(chat_id, user.id)
    await db.execute(
        update(Attachment).where(Attachment.storage_key == sent).values(message_seq=seq)
    )
    deleted_message = await add_attachment(
        db, chat_id, user.id, upload_dir, age_hours=48, sent=True
    )
    orphan = upload_dir / str(uuid.uuid4())
    orphan.write_bytes(b"x")
    (upload_dir / "notes.txt").write_bytes(b"x")
    hex_name = uuid.uuid4().hex
    (upload_dir / hex_name).write_bytes(b"x")

    await attachment_service.sweep(db)

    assert await row_keys(db) == {fresh, sent, deleted_message}
    assert sorted(path.name for path in upload_dir.iterdir()) == sorted(
        ["notes.txt", hex_name, str(fresh), str(sent), str(deleted_message)]
    )
    assert not (upload_dir / str(stale)).exists()
    assert not orphan.exists()


async def test_the_sweep_over_an_empty_table_and_an_empty_directory_does_nothing(db, upload_dir):
    await attachment_service.sweep(db)

    assert list(upload_dir.iterdir()) == []


async def test_the_sweep_over_a_missing_upload_directory_does_nothing(db, upload_dir):
    upload_dir.rmdir()

    await attachment_service.sweep(db)


async def test_an_orphan_that_cannot_be_removed_is_logged_and_the_sweep_goes_on(
    db, upload_dir, caplog
):
    stuck = upload_dir / str(uuid.uuid4())
    stuck.mkdir()
    (stuck / "inside").write_bytes(b"x")
    other = upload_dir / str(uuid.uuid4())
    other.write_bytes(b"x")

    with caplog.at_level(logging.WARNING):
        await attachment_service.sweep(db)

    assert stuck.is_dir()
    assert not other.exists()
    assert stuck.name in caplog.text


async def test_the_sweep_commits_the_stale_delete_before_it_looks_keys_up(
    db, user, upload_dir, monkeypatch
):
    chat_id = (await chat_repository.create(db, obj_in={"kind": "room"})).id
    sent = await add_attachment(db, chat_id, user.id, upload_dir, age_hours=48, sent=True)
    orphan = upload_dir / str(uuid.uuid4())
    orphan.write_bytes(b"x")
    calls: list[str] = []
    for name in ("delete_stale_pending", "existing_keys"):
        original = getattr(attachment_repository, name)

        async def wrapped(*args, _original=original, _name=name, **kwargs):
            calls.append(_name)
            return await _original(*args, **kwargs)

        monkeypatch.setattr(attachment_repository, name, wrapped)
    commit = db.commit

    async def committed():
        calls.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", committed)

    await attachment_service.sweep(db)

    assert calls == ["delete_stale_pending", "commit", "existing_keys"]
    assert (upload_dir / str(sent)).exists()
    assert not orphan.exists()
