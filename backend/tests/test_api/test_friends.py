from sqlalchemy import func, select

from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friendship import Friendship
from tests.test_api.test_chats import dialog_row, unread_of
from tests.test_api.test_dialogs import READ_ONLY
from tests.test_api.test_friend_requests import REQUESTS_URL, befriend, send_request
from tests.test_api.test_messages import MESSAGES_URL, payload
from tests.test_api.test_room_invitations import assert_nothing_pending
from tests.test_api.test_room_membership import next_event, open_socket

FRIENDS_URL = "/api/v1/friends/"
NOT_A_FRIEND = {"detail": "This user is not your friend"}


async def row_count(db, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def test_removing_a_friend_freezes_the_dialog_and_both_sockets_hear_only_the_ids(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, ws_connect
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    posted = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("hi"))
    assert posted.status_code == 201
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    carol_socket = await open_socket(ws_connect, carol_client)

    response = await signed_in_client.delete(f"{FRIENDS_URL}{bob.id}")

    assert response.status_code == 204
    assert await row_count(db, Friendship) == 0
    assert await row_count(db, DmPair) == 1
    assert await row_count(db, ChatMember) == 2
    assert await next_event(alice_socket) == {
        "type": "friendship.deleted",
        "friendship": {"chat_id": chat_id, "partner_id": bob.id},
    }
    assert await next_event(bob_socket) == {
        "type": "friendship.deleted",
        "friendship": {"chat_id": chat_id, "partner_id": user.id},
    }
    await assert_nothing_pending(alice_socket, user.id)
    await assert_nothing_pending(bob_socket, bob.id)
    await assert_nothing_pending(carol_socket, carol.id)
    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, bob, can_post=False)
    assert await unread_of(bob_client, chat_id) == dialog_row(
        chat_id, user, can_post=False, unread_count=1
    )
    for client in (signed_in_client, bob_client):
        refused = await client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("again"))
        assert (refused.status_code, refused.json()) == (403, READ_ONLY)
        history = await client.get(MESSAGES_URL.format(chat_id=chat_id))
        assert [item["text"] for item in history.json()["items"]] == ["hi"]
    for socket in (alice_socket, bob_socket, carol_socket):
        await socket.disconnect()


async def test_a_non_friend_answers_404_and_writes_nothing(
    db, user, bob, carol, signed_in_client, bob_client, carol_client
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    assert (await signed_in_client.delete(f"{FRIENDS_URL}{bob.id}")).status_code == 204

    for client, target in (
        (bob_client, user.id),
        (signed_in_client, user.id),
        (carol_client, bob.id),
    ):
        response = await client.delete(f"{FRIENDS_URL}{target}")

        assert (response.status_code, response.json()) == (404, NOT_A_FRIEND)
    assert await row_count(db, DmPair) == 1


async def test_friends_again_after_a_removal_reuse_the_same_dialog(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    await signed_in_client.delete(f"{FRIENDS_URL}{bob.id}")

    request_id = await send_request(bob_client, "alice")
    accepted = await signed_in_client.post(f"{REQUESTS_URL}{request_id}/accept")

    assert accepted.status_code == 204
    assert await row_count(db, DmPair) == 1
    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, bob)
