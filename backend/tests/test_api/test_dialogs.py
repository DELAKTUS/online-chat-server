import pytest
from sqlalchemy import delete, func, select

from app.models.chat_member import ChatMember
from app.models.friendship import Friendship
from app.models.message import Message
from app.models.room_ban import RoomBan
from app.models.room_invitation import RoomInvitation
from app.repositories.chat_member import chat_member_repository
from app.repositories.user_ban import user_ban_repository
from tests.test_api.test_friend_requests import befriend
from tests.test_api.test_messages import MESSAGE_URL, MESSAGES_URL, payload
from tests.test_api.test_room_membership import next_event, open_socket


async def test_a_message_in_the_dialog_reaches_the_partner_and_is_in_the_history(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    bob_socket = await open_socket(ws_connect, bob_client)

    posted = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("hi"))

    assert posted.status_code == 201
    assert (await next_event(bob_socket))["message"]["text"] == "hi"
    history = await bob_client.get(MESSAGES_URL.format(chat_id=chat_id))
    assert [item["text"] for item in history.json()["items"]] == ["hi"]
    await bob_socket.disconnect()


async def test_the_dialog_has_exactly_the_two_friends_and_no_admin(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    response = await signed_in_client.get(f"/api/v1/chats/{chat_id}/members")

    assert response.status_code == 200
    assert sorted((item["username"], item["role"]) for item in response.json()) == [
        ("alice", "member"),
        ("bob", "member"),
    ]


async def test_nobody_deletes_the_partners_dialog_message(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    posted = await bob_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("mine"))
    seq = posted.json()["seq"]

    response = await signed_in_client.delete(MESSAGE_URL.format(chat_id=chat_id, seq=seq))

    assert response.status_code == 403
    assert response.json() == {"detail": "You can delete only your own messages"}
    assert await db.scalar(select(Message.text).where(Message.chat_id == chat_id)) == "mine"


async def test_a_stranger_cannot_read_the_dialog(
    db, user, bob, carol, signed_in_client, bob_client, carol_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    history = await carol_client.get(MESSAGES_URL.format(chat_id=chat_id))
    members = await carol_client.get(f"/api/v1/chats/{chat_id}/members")

    assert history.status_code == 403
    assert members.status_code == 403


READ_ONLY = {"detail": "This conversation is read-only"}
FILE_URL = "/api/v1/attachments/{attachment_id}/file"


async def send_with_file(client, upload, chat_id: int, text: str = "file") -> tuple[int, int]:
    uploaded = (await upload(client, chat_id)).json()
    body = {**payload(text), "attachment_id": uploaded["id"]}
    posted = await client.post(MESSAGES_URL.format(chat_id=chat_id), json=body)
    assert posted.status_code == 201
    return posted.json()["seq"], uploaded["id"]


async def unfriend(db, a, b) -> None:
    await db.execute(
        delete(Friendship).where(
            Friendship.user_low == min(a.id, b.id), Friendship.user_high == max(a.id, b.id)
        )
    )
    await db.commit()


async def ban(db, banner, banned) -> None:
    await user_ban_repository.create(db, obj_in={"banner_id": banner.id, "banned_id": banned.id})
    await db.commit()


async def message_count(db, chat_id: int) -> int:
    return await db.scalar(
        select(func.count()).select_from(Message).where(Message.chat_id == chat_id)
    )


async def test_friends_upload_into_the_dialog_and_both_download_the_file(
    db, user, bob, signed_in_client, bob_client, upload
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    uploaded = await upload(bob_client, chat_id)

    assert uploaded.status_code == 201
    await bob_client.post(
        MESSAGES_URL.format(chat_id=chat_id),
        json={**payload("file"), "attachment_id": uploaded.json()["id"]},
    )
    for client in (signed_in_client, bob_client):
        response = await client.get(FILE_URL.format(attachment_id=uploaded.json()["id"]))
        assert (response.status_code, response.content) == (200, b"hello")


CAUSES = ["unfriend", "ban_by_bob", "ban_by_alice", "partner_row_gone"]


async def make_read_only(db, cause, chat_id, alice, bob) -> None:
    if cause == "unfriend":
        await unfriend(db, alice, bob)
    elif cause == "ban_by_bob":
        await ban(db, bob, alice)
    elif cause == "ban_by_alice":
        await ban(db, alice, bob)
    else:
        await chat_member_repository.remove(db, id=(chat_id, bob.id))
        await db.commit()


@pytest.mark.parametrize("cause", CAUSES)
async def test_a_read_only_dialog_refuses_send_edit_delete_and_upload_to_the_remaining_members(
    cause, db, user, bob, signed_in_client, bob_client, upload
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    posted = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("mine"))
    seq = posted.json()["seq"]
    await make_read_only(db, cause, chat_id, user, bob)
    participants = (
        [signed_in_client] if cause == "partner_row_gone" else [signed_in_client, bob_client]
    )

    for client in participants:
        sent = await client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("late"))
        assert (sent.status_code, sent.json()) == (403, READ_ONLY)
        uploaded = await upload(client, chat_id)
        assert (uploaded.status_code, uploaded.json()) == (403, READ_ONLY)
    edited = await signed_in_client.patch(
        MESSAGE_URL.format(chat_id=chat_id, seq=seq), json={"text": "changed"}
    )
    deleted = await signed_in_client.delete(MESSAGE_URL.format(chat_id=chat_id, seq=seq))
    assert (edited.status_code, edited.json()) == (403, READ_ONLY)
    assert (deleted.status_code, deleted.json()) == (403, READ_ONLY)
    assert await db.scalar(select(Message.text).where(Message.chat_id == chat_id)) == "mine"
    assert await message_count(db, chat_id) == 1


async def test_a_read_only_dialog_refuses_the_partners_edit_and_delete_of_a_message_with_one_text(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    posted = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("mine"))
    url = MESSAGE_URL.format(chat_id=chat_id, seq=posted.json()["seq"])
    await unfriend(db, user, bob)

    edited = await bob_client.patch(url, json={"text": "changed"})
    deleted = await bob_client.delete(url)

    assert (edited.status_code, edited.json()) == (403, READ_ONLY)
    assert (deleted.status_code, deleted.json()) == (403, READ_ONLY)


@pytest.mark.parametrize("cause", ["unfriend", "ban_by_bob"])
async def test_a_read_only_dialog_keeps_history_and_files_readable_to_both_and_closed_to_a_stranger(
    cause, db, user, bob, carol, signed_in_client, bob_client, carol_client, upload
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("first"))
    _, attachment_id = await send_with_file(bob_client, upload, chat_id)
    await make_read_only(db, cause, chat_id, user, bob)

    for client in (signed_in_client, bob_client):
        history = await client.get(MESSAGES_URL.format(chat_id=chat_id))
        assert [item["text"] for item in history.json()["items"]] == ["first", "file"]
        file = await client.get(FILE_URL.format(attachment_id=attachment_id))
        assert (file.status_code, file.content) == (200, b"hello")
    assert (await carol_client.get(MESSAGES_URL.format(chat_id=chat_id))).status_code == 403
    assert (await carol_client.get(f"/api/v1/chats/{chat_id}/members")).status_code == 403
    assert (await carol_client.get(FILE_URL.format(attachment_id=attachment_id))).status_code == 403


async def test_a_room_keeps_the_not_a_member_text_on_every_message_route(
    carol_client, signed_in_client
):
    room = await signed_in_client.post(
        "/api/v1/rooms/", json={"name": "plain", "visibility": "public"}
    )
    chat_id = room.json()["chat_id"]
    expected = {"detail": "You are not a member of this chat"}

    sent = await carol_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("hi"))
    edited = await carol_client.patch(
        MESSAGE_URL.format(chat_id=chat_id, seq=1), json={"text": "x"}
    )
    deleted = await carol_client.delete(MESSAGE_URL.format(chat_id=chat_id, seq=1))

    assert [(r.status_code, r.json()) for r in (sent, edited, deleted)] == [(403, expected)] * 3


ROOM_ONLY_ROUTES = [
    ("PUT", "/api/v1/rooms/{c}", {"name": "renamed", "description": "", "visibility": "public"}),
    ("DELETE", "/api/v1/rooms/{c}", None),
    ("POST", "/api/v1/rooms/{c}/join", None),
    ("POST", "/api/v1/rooms/{c}/leave", None),
    ("DELETE", "/api/v1/rooms/{c}/members/{bob}?cause=removed", None),
    ("DELETE", "/api/v1/rooms/{c}/members/{bob}?cause=banned", None),
    ("PATCH", "/api/v1/rooms/{c}/members/{bob}", {"role": "admin"}),
    ("GET", "/api/v1/rooms/{c}/bans", None),
    ("DELETE", "/api/v1/rooms/{c}/bans/{bob}", None),
    ("POST", "/api/v1/rooms/{c}/invitations", {"username": "carol"}),
    ("POST", "/api/v1/invitations/{c}/accept", None),
]


@pytest.mark.parametrize(("method", "url", "body"), ROOM_ONLY_ROUTES)
async def test_a_room_only_route_answers_404_on_a_dialog_and_changes_nothing(
    method, url, body, db, user, bob, carol, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)

    response = await signed_in_client.request(method, url.format(c=chat_id, bob=bob.id), json=body)

    assert response.status_code == 404
    members = await db.execute(
        select(ChatMember.user_id, ChatMember.role).where(ChatMember.chat_id == chat_id)
    )
    assert sorted(tuple(row) for row in members) == sorted(
        [(user.id, "member"), (bob.id, "member")]
    )
    for model in (RoomBan, RoomInvitation):
        count = await db.scalar(
            select(func.count()).select_from(model).where(model.chat_id == chat_id)
        )
        assert count == 0
