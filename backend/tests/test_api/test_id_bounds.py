import uuid

import pytest

INT_OVER = 2**31
BIGINT_OVER = 2**63
CHATS = "/api/v1/chats"
BODY = {"text": "hi", "client_msg_id": str(uuid.uuid4())}


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", f"{CHATS}/{INT_OVER}/messages", BODY),
        ("PATCH", f"{CHATS}/{INT_OVER}/messages/1", {"text": "hi"}),
        ("DELETE", f"{CHATS}/{INT_OVER}/messages/1", None),
        ("GET", f"{CHATS}/{INT_OVER}/messages", None),
        ("GET", f"{CHATS}/{INT_OVER}/members", None),
        ("POST", f"/api/v1/rooms/{INT_OVER}/join", None),
        ("POST", f"/api/v1/rooms/{INT_OVER}/leave", None),
    ],
)
async def test_a_chat_id_above_the_integer_column_answers_422(signed_in_client, method, path, body):
    assert (await signed_in_client.request(method, path, json=body)).status_code == 422


@pytest.mark.parametrize(("method", "body"), [("PATCH", {"text": "hi"}), ("DELETE", None)])
async def test_a_seq_above_the_bigint_column_answers_422(signed_in_client, method, body):
    response = await signed_in_client.request(
        method, f"{CHATS}/1/messages/{BIGINT_OVER}", json=body
    )

    assert response.status_code == 422


@pytest.mark.parametrize("param", ["before_seq", "after_seq"])
async def test_a_history_cursor_above_the_bigint_column_answers_422(signed_in_client, param):
    response = await signed_in_client.get(f"{CHATS}/1/messages", params={param: BIGINT_OVER})

    assert response.status_code == 422


async def test_a_reply_to_seq_above_the_bigint_column_answers_422(signed_in_client):
    body = {**BODY, "reply_to_seq": BIGINT_OVER}

    assert (await signed_in_client.post(f"{CHATS}/1/messages", json=body)).status_code == 422


async def test_an_attachment_id_above_the_integer_column_answers_422(signed_in_client):
    body = {**BODY, "attachment_id": INT_OVER}

    assert (await signed_in_client.post(f"{CHATS}/1/messages", json=body)).status_code == 422


@pytest.mark.parametrize("path", ["/api/v1/rooms/", "/api/v1/sessions/"])
async def test_an_offset_above_the_bigint_column_answers_422(signed_in_client, path):
    response = await signed_in_client.get(path, params={"skip": BIGINT_OVER})

    assert response.status_code == 422


async def test_a_session_id_above_the_integer_column_answers_422(signed_in_client):
    response = await signed_in_client.delete(f"/api/v1/sessions/{INT_OVER}")

    assert response.status_code == 422


async def test_a_chat_id_above_the_integer_column_answers_422_on_an_upload(signed_in_client):
    response = await signed_in_client.post(
        "/api/v1/attachments",
        data={"chat_id": str(INT_OVER)},
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 422


async def test_an_attachment_id_above_the_integer_column_answers_422_on_a_download(
    signed_in_client,
):
    response = await signed_in_client.get(f"/api/v1/attachments/{INT_OVER}/file")

    assert response.status_code == 422


async def test_an_attachment_id_above_the_integer_column_answers_422_on_a_discard(
    signed_in_client,
):
    response = await signed_in_client.delete(f"/api/v1/attachments/{INT_OVER}")

    assert response.status_code == 422
