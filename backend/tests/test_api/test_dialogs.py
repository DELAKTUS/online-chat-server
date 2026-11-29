from sqlalchemy import select

from app.models.message import Message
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
