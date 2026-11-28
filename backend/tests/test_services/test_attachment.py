import io
import struct
from pathlib import Path

import pytest

from app.services.attachment import UploadTooLarge, clean_name, sniff_image, store_blob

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
        store(png(IMAGE_MAX + 1), tmp_path / "blob")

    assert refused.value.is_image is True
    assert not (tmp_path / "blob").exists()


def test_a_text_file_over_three_mib_is_stored_as_octet_stream(tmp_path):
    data = b"a" * (IMAGE_MAX + 1)

    assert store(data, tmp_path / "blob") == ("application/octet-stream", IMAGE_MAX + 1)
    assert (tmp_path / "blob").read_bytes() == data


def test_a_file_of_exactly_twenty_mib_is_stored(tmp_path):
    assert store(b"a" * FILE_MAX, tmp_path / "blob") == ("application/octet-stream", FILE_MAX)
    assert (tmp_path / "blob").stat().st_size == FILE_MAX


def test_a_file_one_byte_over_twenty_mib_is_refused_and_leaves_nothing(tmp_path):
    with pytest.raises(UploadTooLarge) as refused:
        store(b"a" * (FILE_MAX + 1), tmp_path / "blob")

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
