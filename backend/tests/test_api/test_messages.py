import json
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.models.attachment import Attachment
from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.message import Message
from app.models.user import User
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.friendship import friendship_repository
from app.repositories.message import message_repository
from tests.test_api.test_room_membership import ROOMS_URL, make_room, next_event, open_socket
from tests.test_api.test_room_moderation import join_as
from tests.test_repositories.test_friendship import ordered

MESSAGES_URL = "/api/v1/chats/{chat_id}/messages"
MESSAGE_URL = "/api/v1/chats/{chat_id}/messages/{seq}"


@pytest_asyncio.fixture(loop_scope="session")
async def chat_id(db, user):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat.id, "user_id": user.id, "role": "member"}
    )
    await db.commit()
    return chat.id


async def seed(db, chat_id: int, author_id: int, count: int) -> None:
    for _ in range(count):
        seq = await chat_repository.next_seq(db, chat_id=chat_id)
        await message_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "seq": seq,
                "author_id": author_id,
                "text": f"m{seq}",
                "client_msg_id": uuid.uuid4(),
            },
        )
    await db.commit()


def seqs(response) -> list[int]:
    return [item["seq"] for item in response.json()["items"]]


def payload(text: str, reply_to_seq: int | None = None) -> dict[str, str | int]:
    body: dict[str, str | int] = {"text": text, "client_msg_id": str(uuid.uuid4())}
    if reply_to_seq is not None:
        body["reply_to_seq"] = reply_to_seq
    return body


async def stored_count(db, chat_id: int) -> int:
    return await db.scalar(
        select(func.count()).select_from(Message).where(Message.chat_id == chat_id)
    )


async def test_a_reply_keeps_reply_to_seq_and_reads_null_quote_once_the_original_is_gone(
    db, signed_in_client, chat_id
):
    url = MESSAGES_URL.format(chat_id=chat_id)
    await signed_in_client.post(url, json=payload("original"))
    reply = await signed_in_client.post(url, json=payload("answer", reply_to_seq=1))
    assert reply.json()["reply_to"]["snippet"] == "original"

    await db.execute(delete(Message).where(Message.chat_id == chat_id, Message.seq == 1))
    db.expire_all()
    history = await signed_in_client.get(url)

    answer = history.json()["items"][0]
    assert (answer["reply_to_seq"], answer["reply_to"]) == (1, None)


async def last_seq(db, chat_id: int) -> int:
    return await db.scalar(select(Chat.last_seq).where(Chat.id == chat_id))


async def test_reply_to_seq_zero_answers_422(signed_in_client, chat_id):
    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("hi", reply_to_seq=0)
    )
    assert response.status_code == 422


async def test_reply_to_a_seq_not_yet_allocated_answers_422_and_changes_nothing(
    db, user, signed_in_client, chat_id
):
    await seed(db, chat_id, user.id, 3)

    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("hi", reply_to_seq=4)
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "The message you are replying to does not exist"
    assert await stored_count(db, chat_id) == 3
    assert await last_seq(db, chat_id) == 3


async def test_reply_to_a_row_that_is_gone_is_accepted_with_null_quote(
    db, user, signed_in_client, chat_id
):
    await seed(db, chat_id, user.id, 2)
    await db.execute(delete(Message).where(Message.chat_id == chat_id, Message.seq == 1))
    db.expire_all()

    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("hi", reply_to_seq=1)
    )

    assert response.status_code == 201
    assert (response.json()["reply_to_seq"], response.json()["reply_to"]) == (1, None)


async def test_blank_reply_answers_422(signed_in_client, chat_id):
    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("  ", reply_to_seq=1)
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Message cannot be empty"


async def test_send_without_reply_to_seq_stores_none(signed_in_client, chat_id):
    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("plain")
    )
    assert response.status_code == 201
    assert (response.json()["reply_to_seq"], response.json()["reply_to"]) == (None, None)


@pytest.mark.parametrize(("seq", "reply_to_seq"), [(1, 1), (2, 2), (2, 0)])
async def test_database_refuses_reply_to_seq_outside_one_to_seq_minus_one(
    db, user, chat_id, seq, reply_to_seq
):
    with pytest.raises(IntegrityError) as raised:
        await message_repository.create(
            db,
            obj_in={
                "chat_id": chat_id,
                "seq": seq,
                "author_id": user.id,
                "text": "x",
                "client_msg_id": uuid.uuid4(),
                "reply_to_seq": reply_to_seq,
            },
        )
    assert raised.value.orig.diag.constraint_name == "ck_messages_reply_to_seq"


async def test_3072_bytes_of_emoji_are_accepted(signed_in_client, chat_id):
    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("😀" * 768)
    )
    assert response.status_code == 201


async def test_3073_bytes_are_refused(signed_in_client, chat_id):
    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("a" + "😀" * 768)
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
    response = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload(text))
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == message


async def send_attachment(client, chat_id: int, attachment_id: int, **fields):
    return await client.post(
        MESSAGES_URL.format(chat_id=chat_id),
        json={**payload(""), "attachment_id": attachment_id, **fields},
    )


async def test_attachment_only_send_stores_empty_text_and_binds_the_attachment(
    db, signed_in_client, upload, chat_id
):
    uploaded = (await upload(signed_in_client, chat_id)).json()

    response = await send_attachment(signed_in_client, chat_id, uploaded["id"])

    assert response.status_code == 201
    assert (response.json()["text"], response.json()["attachment"]["id"]) == ("", uploaded["id"])
    assert await db.scalar(select(Attachment.message_seq)) == 1


@pytest.mark.parametrize(("comment", "stored"), [("  latest  ", "latest"), ("   ", None)])
async def test_comment_is_trimmed_and_a_blank_comment_is_stored_as_null(
    db, signed_in_client, upload, chat_id, comment, stored
):
    uploaded = (await upload(signed_in_client, chat_id)).json()

    response = await send_attachment(signed_in_client, chat_id, uploaded["id"], comment=comment)

    assert response.status_code == 201
    assert response.json()["attachment"]["comment"] == stored
    assert await db.scalar(select(Attachment.comment)) == stored


async def test_oversize_comment_answers_422_and_leaves_the_upload_unsent(
    db, signed_in_client, upload, chat_id
):
    uploaded = (await upload(signed_in_client, chat_id)).json()

    response = await send_attachment(signed_in_client, chat_id, uploaded["id"], comment="a" * 3073)

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Comment is too long (max 3 KB)"
    assert await db.scalar(select(Attachment.sent_at)) is None


async def test_a_reply_to_an_attachment_only_message_quotes_the_file_name(
    signed_in_client, upload, chat_id
):
    uploaded = (await upload(signed_in_client, chat_id, name="spec-v3.txt")).json()
    await send_attachment(signed_in_client, chat_id, uploaded["id"])
    url = MESSAGES_URL.format(chat_id=chat_id)

    created = await signed_in_client.post(url, json=payload("see this", reply_to_seq=1))

    assert created.json()["reply_to"]["snippet"] == "spec-v3.txt"
    history = (await signed_in_client.get(url)).json()["items"]
    assert history[1]["reply_to"] == created.json()["reply_to"]
    assert set(history[1]["reply_to"]) == {"seq", "author_id", "author", "snippet"}


async def test_missing_client_msg_id_is_refused(signed_in_client, chat_id):
    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json={"text": "hi"}
    )
    assert response.status_code == 422


async def test_text_is_stored_exactly_as_sent(db, signed_in_client, chat_id):
    text = "line one\nline two 👋"
    response = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload(text))
    assert response.status_code == 201
    assert response.json()["text"] == text
    assert await db.scalar(select(Message.text).where(Message.chat_id == chat_id)) == text


async def test_unknown_chat_answers_404(signed_in_client):
    response = await signed_in_client.post(MESSAGES_URL.format(chat_id=999999), json=payload("hi"))
    assert response.status_code == 404
    assert response.json()["detail"] == "Chat not found"


async def test_non_member_answers_403(bob_client, chat_id):
    response = await bob_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("hi"))
    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this chat"


async def test_missing_cookie_answers_401(client, chat_id):
    response = await client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("hi"))
    assert response.status_code == 401


async def test_repeated_client_msg_id_answers_409_with_one_row(db, signed_in_client, chat_id):
    body = payload("hi")
    first = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=body)
    second = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=body)
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"] == "Message already sent"
    assert await stored_count(db, chat_id) == 1


async def test_send_without_other_online_members_answers_201(signed_in_client, chat_id):
    response = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("alone")
    )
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


@pytest_asyncio.fixture(loop_scope="session")
async def long_chat_id(db, user, chat_id):
    await seed(db, chat_id, user.id, 120)
    return chat_id


async def test_newest_page_and_backward_paging_walk_the_whole_history(
    signed_in_client, long_chat_id
):
    newest = await signed_in_client.get(MESSAGES_URL.format(chat_id=long_chat_id))
    older = await signed_in_client.get(
        MESSAGES_URL.format(chat_id=long_chat_id), params={"before_seq": 71}
    )
    oldest = await signed_in_client.get(
        MESSAGES_URL.format(chat_id=long_chat_id), params={"before_seq": 21}
    )

    assert newest.status_code == 200
    assert (seqs(newest), newest.json()["has_more"]) == (list(range(71, 121)), True)
    assert (seqs(older), older.json()["has_more"]) == (list(range(21, 71)), True)
    assert (seqs(oldest), oldest.json()["has_more"]) == (list(range(1, 21)), False)


async def test_after_seq_pages_forward_in_ascending_order(signed_in_client, long_chat_id):
    url = MESSAGES_URL.format(chat_id=long_chat_id)
    tail = await signed_in_client.get(url, params={"after_seq": 100})
    head = await signed_in_client.get(url, params={"after_seq": 0, "limit": 50})

    assert (seqs(tail), tail.json()["has_more"]) == (list(range(101, 121)), False)
    assert (seqs(head), head.json()["has_more"]) == (list(range(1, 51)), True)


async def test_after_the_last_seq_the_page_is_empty(signed_in_client, long_chat_id):
    response = await signed_in_client.get(
        MESSAGES_URL.format(chat_id=long_chat_id), params={"after_seq": 120}
    )

    assert response.status_code == 200
    assert response.json() == {"items": [], "has_more": False}


async def test_both_cursors_answer_422(signed_in_client, chat_id):
    response = await signed_in_client.get(
        MESSAGES_URL.format(chat_id=chat_id), params={"before_seq": 5, "after_seq": 1}
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Use before_seq or after_seq, not both"


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 101}, {"before_seq": 0}, {"after_seq": -1}]
)
async def test_out_of_range_params_answer_422(signed_in_client, chat_id, params):
    response = await signed_in_client.get(MESSAGES_URL.format(chat_id=chat_id), params=params)

    assert response.status_code == 422


async def test_history_of_a_chat_the_caller_is_not_in_answers_403(bob_client, chat_id):
    response = await bob_client.get(MESSAGES_URL.format(chat_id=chat_id))

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this chat"


async def test_history_of_an_unknown_chat_answers_404(signed_in_client):
    response = await signed_in_client.get(MESSAGES_URL.format(chat_id=999999))

    assert response.status_code == 404
    assert response.json()["detail"] == "Chat not found"


async def test_history_without_a_cookie_answers_401(client, chat_id):
    assert (await client.get(MESSAGES_URL.format(chat_id=chat_id))).status_code == 401


async def test_a_member_without_a_socket_reads_the_messages_it_missed_once(
    db, bob, signed_in_client, bob_client, chat_id
):
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await db.commit()
    for text in ("one", "two", "three"):
        await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload(text))

    response = await bob_client.get(MESSAGES_URL.format(chat_id=chat_id))

    assert [item["text"] for item in response.json()["items"]] == ["one", "two", "three"]


async def test_a_late_joiner_reads_the_history_from_the_first_message(
    db, user, bob, bob_client, chat_id
):
    await seed(db, chat_id, user.id, 5)
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await db.commit()

    response = await bob_client.get(MESSAGES_URL.format(chat_id=chat_id))

    assert seqs(response) == [1, 2, 3, 4, 5]


async def test_a_message_keeps_its_text_when_its_author_is_deleted(
    db, bob, signed_in_client, chat_id
):
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await seed(db, chat_id, bob.id, 1)
    await db.execute(delete(User).where(User.id == bob.id))
    db.expire_all()

    response = await signed_in_client.get(MESSAGES_URL.format(chat_id=chat_id))

    item = response.json()["items"][0]
    assert (item["text"], item["author_id"], item["author"]) == ("m1", None, None)


@pytest_asyncio.fixture(loop_scope="session")
async def shared_chat_id(db, bob, chat_id):
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await db.commit()
    return chat_id


async def edit(client, chat_id: int, seq: int, text: str, **fields):
    return await client.patch(
        MESSAGE_URL.format(chat_id=chat_id, seq=seq), json={"text": text, **fields}
    )


async def test_author_edit_answers_200_and_reaches_another_members_socket(
    bob_client, signed_in_client, shared_chat_id, ws_connect
):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=shared_chat_id), json=payload("old"))
    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"

    response = await edit(signed_in_client, shared_chat_id, 1, "new\nline 👋")

    assert response.status_code == 200
    body = response.json()
    assert (body["text"], body["reply_to_seq"], body["reply_to"]) == ("new\nline 👋", None, None)
    assert body["edited_at"] is not None
    frame = await socket.recv()
    assert json.loads(frame["text"]) == {"type": "message.updated", "message": body}
    await socket.disconnect()


async def test_edit_is_published_only_after_the_commit(
    db, signed_in_client, shared_chat_id, monkeypatch
):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=shared_chat_id), json=payload("old"))
    calls: list[str] = []
    commit, publish = db.commit, hub.publish

    async def spy_commit() -> None:
        calls.append("commit")
        await commit()

    def spy_publish(topic, event) -> None:
        calls.append("publish")
        publish(topic, event)

    monkeypatch.setattr(db, "commit", spy_commit)
    monkeypatch.setattr(hub, "publish", spy_publish)

    response = await edit(signed_in_client, shared_chat_id, 1, "new")

    assert response.status_code == 200
    assert calls == ["commit", "publish"]


async def test_edit_with_the_unchanged_text_writes_nothing_and_publishes_nothing(
    monkeypatch, signed_in_client, shared_chat_id
):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=shared_chat_id), json=payload("same"))
    published: list[object] = []
    monkeypatch.setattr(hub, "publish", lambda topic, event: published.append(event))

    response = await edit(signed_in_client, shared_chat_id, 1, "same")

    assert response.status_code == 200
    assert (response.json()["text"], response.json()["edited_at"]) == ("same", None)
    assert published == []


async def test_edit_of_another_members_message_answers_403(
    bob_client, signed_in_client, shared_chat_id
):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=shared_chat_id), json=payload("mine"))

    response = await edit(bob_client, shared_chat_id, 1, "hijacked")

    assert response.status_code == 403
    assert response.json()["detail"] == "You can edit only your own messages"
    history = await signed_in_client.get(MESSAGES_URL.format(chat_id=shared_chat_id))
    assert history.json()["items"][0]["text"] == "mine"


async def test_edit_by_a_non_member_answers_403_even_for_a_missing_seq(bob_client, chat_id):
    response = await edit(bob_client, chat_id, 999, "x")

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this chat"


async def test_edit_of_a_missing_seq_answers_404(signed_in_client, chat_id):
    response = await edit(signed_in_client, chat_id, 999, "x")

    assert response.status_code == 404
    assert response.json()["detail"] == "This message no longer exists"


async def test_edit_in_an_unknown_chat_answers_404(signed_in_client):
    response = await edit(signed_in_client, 999999, 1, "x")

    assert response.status_code == 404
    assert response.json()["detail"] == "Chat not found"


async def test_edit_without_a_cookie_answers_401(client, chat_id):
    assert (await edit(client, chat_id, 1, "x")).status_code == 401


async def test_edit_of_seq_zero_answers_422(signed_in_client, chat_id):
    assert (await edit(signed_in_client, chat_id, 0, "x")).status_code == 422


async def test_edit_after_leaving_the_chat_answers_403(db, user, signed_in_client, chat_id):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("mine"))
    await db.execute(
        delete(ChatMember).where(ChatMember.chat_id == chat_id, ChatMember.user_id == user.id)
    )

    response = await edit(signed_in_client, chat_id, 1, "late")

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this chat"


async def test_edit_to_blank_text_answers_422(signed_in_client, chat_id):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("mine"))

    response = await edit(signed_in_client, chat_id, 1, "  \n ")

    assert response.status_code == 422
    assert response.json()["detail"] == "Message cannot be empty"


async def send_with_attachment(client, upload, chat_id: int, text: str, comment: str | None):
    uploaded = (await upload(client, chat_id)).json()
    response = await client.post(
        MESSAGES_URL.format(chat_id=chat_id),
        json={**payload(text), "attachment_id": uploaded["id"], "comment": comment},
    )
    assert response.status_code == 201


@pytest.fixture
def published(monkeypatch) -> list:
    events: list = []
    monkeypatch.setattr(hub, "publish", lambda topic, event: events.append(event))
    return events


async def test_edit_of_an_attachment_message_may_clear_its_text(signed_in_client, upload, chat_id):
    await send_with_attachment(signed_in_client, upload, chat_id, "caption", "latest")

    response = await edit(signed_in_client, chat_id, 1, "")

    assert response.status_code == 200
    assert (response.json()["text"], response.json()["attachment"]["comment"]) == ("", "latest")
    assert response.json()["edited_at"] is not None


async def test_a_comment_only_edit_sets_edited_at_and_publishes_the_new_comment(
    signed_in_client, upload, chat_id, published
):
    await send_with_attachment(signed_in_client, upload, chat_id, "", "latest")
    published.clear()

    response = await edit(signed_in_client, chat_id, 1, "", comment="final")

    assert response.status_code == 200
    assert response.json()["attachment"]["comment"] == "final"
    assert response.json()["edited_at"] is not None
    assert [event.message.attachment.comment for event in published] == ["final"]


async def test_an_edit_changing_neither_text_nor_normalised_comment_writes_nothing(
    signed_in_client, upload, chat_id, published
):
    await send_with_attachment(signed_in_client, upload, chat_id, "same", "final")
    published.clear()

    response = await edit(signed_in_client, chat_id, 1, "same", comment="  final ")

    assert response.status_code == 200
    assert (response.json()["edited_at"], response.json()["attachment"]["comment"]) == (
        None,
        "final",
    )
    assert published == []


async def test_an_edit_with_a_null_comment_clears_it(signed_in_client, upload, chat_id, published):
    await send_with_attachment(signed_in_client, upload, chat_id, "same", "final")
    published.clear()

    response = await edit(signed_in_client, chat_id, 1, "same", comment=None)

    assert response.status_code == 200
    assert response.json()["attachment"]["comment"] is None
    assert response.json()["edited_at"] is not None
    assert len(published) == 1


async def test_an_edit_without_a_comment_key_keeps_the_comment(signed_in_client, upload, chat_id):
    await send_with_attachment(signed_in_client, upload, chat_id, "old", "final")

    response = await edit(signed_in_client, chat_id, 1, "new")

    assert response.status_code == 200
    assert (response.json()["text"], response.json()["attachment"]["comment"]) == ("new", "final")


async def test_an_edit_with_an_oversize_comment_answers_422(signed_in_client, upload, chat_id):
    await send_with_attachment(signed_in_client, upload, chat_id, "same", "final")

    response = await edit(signed_in_client, chat_id, 1, "same", comment="a" * 3073)

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Comment is too long (max 3 KB)"


async def test_edit_over_3072_bytes_answers_422(signed_in_client, chat_id):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("mine"))

    response = await edit(signed_in_client, chat_id, 1, "a" + "😀" * 768)

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Message is too long (max 3 KB)"


async def test_edit_to_3072_bytes_of_emoji_is_stored_exactly(db, signed_in_client, chat_id):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("mine"))

    response = await edit(signed_in_client, chat_id, 1, "😀" * 768)

    assert response.status_code == 200
    assert await db.scalar(select(Message.text).where(Message.chat_id == chat_id)) == "😀" * 768


async def test_a_reply_quotes_the_edited_text_of_its_original(signed_in_client, chat_id):
    url = MESSAGES_URL.format(chat_id=chat_id)
    await signed_in_client.post(url, json=payload("before"))
    await signed_in_client.post(url, json=payload("answer", reply_to_seq=1))

    await edit(signed_in_client, chat_id, 1, "after")

    answer = (await signed_in_client.get(url)).json()["items"][1]
    assert answer["reply_to"]["snippet"] == "after"


async def remove(client, chat_id: int, seq: int):
    return await client.delete(MESSAGE_URL.format(chat_id=chat_id, seq=seq))


async def test_author_delete_answers_204_and_reaches_another_members_socket(
    db, user, bob_client, signed_in_client, shared_chat_id, ws_connect
):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=shared_chat_id), json=payload("bye"))
    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"

    response = await remove(signed_in_client, shared_chat_id, 1)

    assert response.status_code == 204
    assert await stored_count(db, shared_chat_id) == 0
    frame = await socket.recv()
    assert json.loads(frame["text"]) == {
        "type": "message.deleted",
        "message": {"chat_id": shared_chat_id, "seq": 1, "author_id": user.id},
    }
    await socket.disconnect()


async def test_delete_is_published_only_after_the_commit(
    db, signed_in_client, shared_chat_id, monkeypatch
):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=shared_chat_id), json=payload("bye"))
    calls: list[str] = []
    commit, publish = db.commit, hub.publish

    async def spy_commit() -> None:
        calls.append("commit")
        await commit()

    def spy_publish(topic, event) -> None:
        calls.append("publish")
        publish(topic, event)

    monkeypatch.setattr(db, "commit", spy_commit)
    monkeypatch.setattr(hub, "publish", spy_publish)

    response = await remove(signed_in_client, shared_chat_id, 1)

    assert response.status_code == 204
    assert calls == ["commit", "publish"]


async def test_deleting_twice_answers_404_the_second_time(signed_in_client, chat_id):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("bye"))

    first = await remove(signed_in_client, chat_id, 1)
    second = await remove(signed_in_client, chat_id, 1)

    assert first.status_code == 204
    assert second.status_code == 404
    assert second.json()["detail"] == "This message no longer exists"


async def test_delete_of_another_members_message_answers_403(
    db, bob_client, signed_in_client, shared_chat_id
):
    await signed_in_client.post(MESSAGES_URL.format(chat_id=shared_chat_id), json=payload("mine"))

    response = await remove(bob_client, shared_chat_id, 1)

    assert response.status_code == 403
    assert response.json()["detail"] == "You can delete only your own messages"
    assert await stored_count(db, shared_chat_id) == 1


async def test_delete_by_a_non_member_answers_403_even_for_a_missing_seq(bob_client, chat_id):
    response = await remove(bob_client, chat_id, 999)

    assert response.status_code == 403
    assert response.json()["detail"] == "You are not a member of this chat"


async def test_delete_in_an_unknown_chat_answers_404(signed_in_client):
    response = await remove(signed_in_client, 999999, 1)

    assert response.status_code == 404
    assert response.json()["detail"] == "Chat not found"


async def test_delete_without_a_cookie_answers_401(client, chat_id):
    assert (await remove(client, chat_id, 1)).status_code == 401


async def test_delete_of_seq_zero_answers_422(signed_in_client, chat_id):
    assert (await remove(signed_in_client, chat_id, 0)).status_code == 422


async def test_delete_in_one_chat_leaves_the_same_seq_in_another(
    db, user, signed_in_client, chat_id
):
    other = await chat_repository.create(db, obj_in={"kind": "room"})
    await chat_member_repository.create(
        db, obj_in={"chat_id": other.id, "user_id": user.id, "role": "member"}
    )
    await db.commit()
    for target in (chat_id, other.id):
        await signed_in_client.post(MESSAGES_URL.format(chat_id=target), json=payload("same"))

    response = await remove(signed_in_client, chat_id, 1)

    assert response.status_code == 204
    assert (await stored_count(db, chat_id), await stored_count(db, other.id)) == (0, 1)


async def test_a_deleted_seq_is_never_reused(signed_in_client, chat_id):
    url = MESSAGES_URL.format(chat_id=chat_id)
    await signed_in_client.post(url, json=payload("one"))
    await signed_in_client.post(url, json=payload("two"))
    await remove(signed_in_client, chat_id, 2)

    response = await signed_in_client.post(url, json=payload("three"))

    assert response.json()["seq"] == 3


async def test_a_reply_to_a_message_deleted_through_the_route_reads_a_null_quote(
    signed_in_client, chat_id
):
    url = MESSAGES_URL.format(chat_id=chat_id)
    await signed_in_client.post(url, json=payload("original"))
    await signed_in_client.post(url, json=payload("answer", reply_to_seq=1))

    await remove(signed_in_client, chat_id, 1)

    answer = (await signed_in_client.get(url)).json()["items"][0]
    assert (answer["reply_to_seq"], answer["reply_to"]) == (1, None)


async def room_with_admin_bob_and_member_carol(
    db, signed_in_client, bob_client, carol_client, bob, carol
):
    room_id = await make_room(signed_in_client, "general")
    await join_as(db, bob_client, room_id, bob.id, "admin")
    await join_as(db, carol_client, room_id, carol.id)
    return room_id


async def test_admins_delete_any_message_of_their_room_with_the_authors_delete_frame(
    db,
    user,
    bob,
    carol,
    signed_in_client,
    bob_client,
    carol_client,
    add_message,
    ws_connect,
):
    room_id = await room_with_admin_bob_and_member_carol(
        db, signed_in_client, bob_client, carol_client, bob, carol
    )
    by_carol = await add_message(room_id, carol.id)
    by_bob = await add_message(room_id, bob.id)
    by_alice = await add_message(room_id, user.id)
    socket = await open_socket(ws_connect, carol_client)

    deleted = [
        await remove(bob_client, room_id, by_carol),
        await remove(signed_in_client, room_id, by_bob),
        await remove(bob_client, room_id, by_alice),
    ]

    assert [response.status_code for response in deleted] == [204, 204, 204]
    assert await stored_count(db, room_id) == 0
    for seq, author_id in ((by_carol, carol.id), (by_bob, bob.id), (by_alice, user.id)):
        assert await next_event(socket) == {
            "type": "message.deleted",
            "message": {"chat_id": room_id, "seq": seq, "author_id": author_id},
        }
    await socket.disconnect()


async def test_a_plain_room_member_cannot_delete_an_admins_message(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, add_message
):
    room_id = await room_with_admin_bob_and_member_carol(
        db, signed_in_client, bob_client, carol_client, bob, carol
    )
    seq = await add_message(room_id, bob.id)

    response = await remove(carol_client, room_id, seq)

    assert response.status_code == 403
    assert response.json()["detail"] == "You can delete only your own messages"
    assert await stored_count(db, room_id) == 1


async def test_in_a_dialog_a_member_cannot_delete_the_other_members_message(
    db, user, bob, bob_client, add_message
):
    dialog = await chat_repository.create(db, obj_in={"kind": "dm"})
    dialog_id = dialog.id
    for member in (user, bob):
        await chat_member_repository.create(
            db, obj_in={"chat_id": dialog_id, "user_id": member.id, "role": "admin"}
        )
    await friendship_repository.create(db, obj_in=ordered(user, bob))
    await db.commit()
    seq = await add_message(dialog_id, user.id)

    response = await remove(bob_client, dialog_id, seq)

    assert response.status_code == 403
    assert response.json()["detail"] == "You can delete only your own messages"
    assert await stored_count(db, dialog_id) == 1


async def test_an_admin_deletes_a_message_whose_author_account_is_gone(
    db, user, signed_in_client, add_message, ws_connect
):
    room_id = await make_room(signed_in_client, "general")
    seq = await add_message(room_id, None)
    socket = await open_socket(ws_connect, signed_in_client)

    response = await remove(signed_in_client, room_id, seq)

    assert response.status_code == 204
    assert await next_event(socket) == {
        "type": "message.deleted",
        "message": {"chat_id": room_id, "seq": seq, "author_id": None},
    }
    await socket.disconnect()


async def test_an_admin_deleting_the_same_seq_twice_answers_404_the_second_time(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, add_message
):
    room_id = await room_with_admin_bob_and_member_carol(
        db, signed_in_client, bob_client, carol_client, bob, carol
    )
    seq = await add_message(room_id, carol.id)

    first = await remove(bob_client, room_id, seq)
    second = await remove(bob_client, room_id, seq)

    assert (first.status_code, second.status_code) == (204, 404)
    assert second.json()["detail"] == "This message no longer exists"


async def test_an_admin_demoted_to_member_can_no_longer_delete_others_messages(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, add_message
):
    room_id = await room_with_admin_bob_and_member_carol(
        db, signed_in_client, bob_client, carol_client, bob, carol
    )
    seq = await add_message(room_id, carol.id)
    demoted = await signed_in_client.patch(
        f"{ROOMS_URL}{room_id}/members/{bob.id}", json={"role": "member"}
    )

    response = await remove(bob_client, room_id, seq)

    assert demoted.status_code == 200
    assert response.status_code == 403
    assert await stored_count(db, room_id) == 1
