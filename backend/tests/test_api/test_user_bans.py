from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friendship import Friendship
from app.models.user_ban import UserBan
from tests.test_api.test_chats import dialog_row, unread_of
from tests.test_api.test_dialogs import READ_ONLY
from tests.test_api.test_friend_requests import REQUESTS_URL, befriend
from tests.test_api.test_friends import row_count
from tests.test_api.test_messages import MESSAGES_URL, payload
from tests.test_api.test_room_invitations import assert_nothing_pending
from tests.test_api.test_room_membership import make_room, next_event, open_socket, send

BANS_URL = "/api/v1/user-bans/"


async def test_banning_a_friend_ends_the_friendship_freezes_the_dialog_and_tells_only_the_banner(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, ws_connect
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    carol_socket = await open_socket(ws_connect, carol_client)

    response = await signed_in_client.post(BANS_URL, json={"username": "Bob"})

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "banned_id": bob.id,
        "banned": {"id": bob.id, "username": "bob"},
        "created_at": body["created_at"],
    }
    assert await row_count(db, UserBan) == 1
    assert await row_count(db, Friendship) == 0
    assert await row_count(db, DmPair) == 1
    assert await row_count(db, ChatMember) == 2
    assert await next_event(alice_socket) == {"type": "user_ban.created", "user_ban": body}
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
    assert await unread_of(bob_client, chat_id) == dialog_row(chat_id, user, can_post=False)
    for client in (signed_in_client, bob_client):
        refused = await client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("hi"))
        assert (refused.status_code, refused.json()) == (403, READ_ONLY)
    request = await bob_client.post(REQUESTS_URL, json={"username": "alice"})
    assert (request.status_code, request.json()) == (
        403,
        {"detail": "You cannot send a friend request to this user"},
    )
    for socket in (alice_socket, bob_socket, carol_socket):
        await socket.disconnect()


async def test_a_non_friend_can_be_banned_and_hears_nothing(
    db, user, carol, signed_in_client, carol_client, ws_connect
):
    alice_socket = await open_socket(ws_connect, signed_in_client)
    carol_socket = await open_socket(ws_connect, carol_client)

    response = await signed_in_client.post(BANS_URL, json={"username": "carol"})

    assert response.status_code == 201
    assert await row_count(db, UserBan) == 1
    assert (await next_event(alice_socket))["type"] == "user_ban.created"
    await assert_nothing_pending(alice_socket, user.id)
    await assert_nothing_pending(carol_socket, carol.id)
    for socket in (alice_socket, carol_socket):
        await socket.disconnect()


async def test_a_user_ban_leaves_shared_rooms_alone(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "town-square")
    assert (await bob_client.post(f"/api/v1/rooms/{chat_id}/join")).status_code == 201
    members = await row_count(db, ChatMember)
    alice_socket = await open_socket(ws_connect, signed_in_client)

    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201
    assert (await next_event(alice_socket))["type"] == "user_ban.created"
    await send(bob_client, chat_id, "still here")

    assert await row_count(db, ChatMember) == members
    event = await next_event(alice_socket)
    assert (event["type"], event["message"]["text"]) == ("message.created", "still here")
    await alice_socket.disconnect()


async def test_a_second_ban_answers_409_and_changes_nothing(db, bob, signed_in_client):
    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201

    response = await signed_in_client.post(BANS_URL, json={"username": "bob"})

    assert (response.status_code, response.json()) == (
        409,
        {"detail": "You have already banned bob"},
    )
    assert await row_count(db, UserBan) == 1


async def test_banning_yourself_answers_422(db, signed_in_client):
    for name in ("alice", "ALICE"):
        response = await signed_in_client.post(BANS_URL, json={"username": name})

        assert (response.status_code, response.json()) == (
            422,
            {"detail": "You cannot ban yourself"},
        )
    assert await row_count(db, UserBan) == 0


async def test_an_unknown_name_answers_404_naming_it(db, signed_in_client):
    response = await signed_in_client.post(BANS_URL, json={"username": "nobody"})

    assert (response.status_code, response.json()) == (404, {"detail": 'No user named "nobody"'})
    assert await row_count(db, UserBan) == 0
