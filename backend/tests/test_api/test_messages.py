import uuid

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.message import Message
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.message import message_repository

SEND_URL = "/api/v1/chats/{chat_id}/messages"


@pytest_asyncio.fixture(loop_scope="session")
async def chat_id(db, user):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat.id, "user_id": user.id, "role": "member"}
    )
    await db.commit()
    return chat.id


def payload(text: str) -> dict[str, str]:
    return {"text": text, "client_msg_id": str(uuid.uuid4())}


async def stored_count(db, chat_id: int) -> int:
    return await db.scalar(
        select(func.count()).select_from(Message).where(Message.chat_id == chat_id)
    )


async def test_3072_bytes_of_emoji_are_accepted(signed_in_client, chat_id):
    response = await signed_in_client.post(
        SEND_URL.format(chat_id=chat_id), json=payload("😀" * 768)
    )
    assert response.status_code == 201


async def test_3073_bytes_are_refused(signed_in_client, chat_id):
    response = await signed_in_client.post(
        SEND_URL.format(chat_id=chat_id), json=payload("a" + "😀" * 768)
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Message is too long (max 3 KB)"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("  \n ", "Message cannot be empty"),
        ("a\u0000b", "Message cannot contain NUL characters"),
    ],
)
async def test_blank_and_nul_text_are_refused(signed_in_client, chat_id, text, message):
    response = await signed_in_client.post(SEND_URL.format(chat_id=chat_id), json=payload(text))
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == message


async def test_missing_client_msg_id_is_refused(signed_in_client, chat_id):
    response = await signed_in_client.post(SEND_URL.format(chat_id=chat_id), json={"text": "hi"})
    assert response.status_code == 422


async def test_text_is_stored_exactly_as_sent(db, signed_in_client, chat_id):
    text = "line one\nline two 👋"
    response = await signed_in_client.post(SEND_URL.format(chat_id=chat_id), json=payload(text))
    assert response.status_code == 201
    assert response.json()["text"] == text
    assert await db.scalar(select(Message.text).where(Message.chat_id == chat_id)) == text


async def test_unknown_chat_answers_404(signed_in_client):
    response = await signed_in_client.post(SEND_URL.format(chat_id=999999), json=payload("hi"))
    assert response.status_code == 404
    assert response.json()["detail"] == "Chat not found"


async def test_non_member_answers_403(bob_client, chat_id):
    response = await bob_client.post(SEND_URL.format(chat_id=chat_id), json=payload("hi"))
    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this chat"


async def test_missing_cookie_answers_401(client, chat_id):
    response = await client.post(SEND_URL.format(chat_id=chat_id), json=payload("hi"))
    assert response.status_code == 401


async def test_repeated_client_msg_id_answers_409_with_one_row(db, signed_in_client, chat_id):
    body = payload("hi")
    first = await signed_in_client.post(SEND_URL.format(chat_id=chat_id), json=body)
    second = await signed_in_client.post(SEND_URL.format(chat_id=chat_id), json=body)
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"] == "Message already sent"
    assert await stored_count(db, chat_id) == 1


async def test_send_without_other_online_members_answers_201(signed_in_client, chat_id):
    response = await signed_in_client.post(SEND_URL.format(chat_id=chat_id), json=payload("alone"))
    assert response.status_code == 201


async def test_database_refuses_text_over_3072_bytes(db, user, chat_id):
    with pytest.raises(IntegrityError) as raised:
        await message_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "seq": 1,
                "author_id": user.id,
                "text": "a" + "😀" * 768,
                "client_msg_id": uuid.uuid4(),
            },
        )
    assert raised.value.orig.diag.constraint_name == "ck_messages_text_size"
