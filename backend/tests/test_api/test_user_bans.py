from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friendship import Friendship
from app.models.user_ban import UserBan
from tests.test_api.test_chats import dialog_row, unread_of
from tests.test_api.test_dialogs import READ_ONLY
from tests.test_api.test_friend_requests import (
    REQUESTS_URL,
    accept_url,
    befriend,
    request_count,
    send_request,
)
from tests.test_api.test_friends import row_count
from tests.test_api.test_messages import MESSAGES_URL, payload
from tests.test_api.test_room_invitations import (
    assert_nothing_pending,
    invitation_count,
    invite_url,
    user_ban,
)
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


async def test_a_pending_request_from_the_banned_user_is_deleted_and_both_sockets_hear_the_id(
    db, user, carol, signed_in_client, carol_client, ws_connect
):
    request_id = await send_request(carol_client, "alice")
    alice_socket = await open_socket(ws_connect, signed_in_client)
    carol_socket = await open_socket(ws_connect, carol_client)

    assert (await signed_in_client.post(BANS_URL, json={"username": "carol"})).status_code == 201

    assert await request_count(db) == 0
    deleted = {"type": "friend_request.deleted", "friend_request": {"id": request_id}}
    assert (await next_event(alice_socket))["type"] == "user_ban.created"
    assert await next_event(alice_socket) == deleted
    assert await next_event(carol_socket) == deleted
    await assert_nothing_pending(alice_socket, user.id)
    await assert_nothing_pending(carol_socket, carol.id)
    for socket in (alice_socket, carol_socket):
        await socket.disconnect()


async def test_a_pending_request_from_the_banner_is_deleted_too(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    request_id = await send_request(signed_in_client, "bob")
    bob_socket = await open_socket(ws_connect, bob_client)

    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201

    assert await request_count(db) == 0
    assert await next_event(bob_socket) == {
        "type": "friend_request.deleted",
        "friend_request": {"id": request_id},
    }
    await assert_nothing_pending(bob_socket, bob.id)
    await bob_socket.disconnect()


async def test_only_the_invitations_from_the_banned_user_are_deleted(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    bobs_room = await make_room(bob_client, "bob-room", "private")
    alices_room = await make_room(signed_in_client, "alice-room", "private")
    assert (
        await bob_client.post(invite_url(bobs_room), json={"username": "alice"})
    ).status_code == 201
    assert (
        await signed_in_client.post(invite_url(alices_room), json={"username": "bob"})
    ).status_code == 201
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201

    assert await invitation_count(db) == 1
    assert (await next_event(alice_socket))["type"] == "user_ban.created"
    assert await next_event(alice_socket) == {
        "type": "invitation.deleted",
        "invitation": {"chat_id": bobs_room},
    }
    await assert_nothing_pending(alice_socket, user.id)
    await assert_nothing_pending(bob_socket, bob.id)
    for socket in (alice_socket, bob_socket):
        await socket.disconnect()


async def test_a_refused_second_ban_leaves_the_invitation_in_place(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await make_room(bob_client, "bob-room", "private")
    assert (
        await bob_client.post(invite_url(chat_id), json={"username": "alice"})
    ).status_code == 201
    await user_ban(db, user, bob)

    response = await signed_in_client.post(BANS_URL, json={"username": "bob"})

    assert response.status_code == 409
    assert await invitation_count(db) == 1


async def test_the_banner_lists_their_bans_and_the_banned_user_sees_none(
    db, bob, carol, signed_in_client, bob_client
):
    created = []
    for name in ("bob", "carol"):
        response = await signed_in_client.post(BANS_URL, json={"username": name})
        created.append(response.json())

    listed = await signed_in_client.get(BANS_URL)
    hidden = await bob_client.get(BANS_URL)

    assert listed.status_code == 200
    assert len(listed.json()) == 2
    assert all(ban in listed.json() for ban in created)
    assert (hidden.status_code, hidden.json()) == (200, [])


async def test_lifting_a_ban_tells_only_the_banner_and_removes_only_the_ban(
    db, user, bob, signed_in_client, bob_client, ws_connect
):
    await befriend(db, signed_in_client, bob_client, user, bob)
    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    response = await signed_in_client.delete(f"{BANS_URL}{bob.id}")

    assert response.status_code == 204
    assert await row_count(db, UserBan) == 0
    assert await next_event(alice_socket) == {
        "type": "user_ban.deleted",
        "user_ban": {"banned_id": bob.id},
    }
    await assert_nothing_pending(alice_socket, user.id)
    await assert_nothing_pending(bob_socket, bob.id)
    for socket in (alice_socket, bob_socket):
        await socket.disconnect()


async def test_lifting_a_ban_keeps_the_dialog_read_only_until_a_new_request_is_accepted(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201

    assert (await signed_in_client.delete(f"{BANS_URL}{bob.id}")).status_code == 204

    assert await row_count(db, Friendship) == 0
    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, bob, can_post=False)
    assert await unread_of(bob_client, chat_id) == dialog_row(chat_id, user, can_post=False)
    request_id = await send_request(bob_client, "alice")
    assert (await signed_in_client.post(accept_url(request_id))).status_code == 204
    assert await unread_of(signed_in_client, chat_id) == dialog_row(chat_id, bob)
    assert await unread_of(bob_client, chat_id) == dialog_row(chat_id, user)


async def test_lifting_a_ban_that_is_not_there_answers_404_and_the_banned_user_cannot_lift_it(
    db, user, bob, signed_in_client, bob_client
):
    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201
    assert (await signed_in_client.delete(f"{BANS_URL}{bob.id}")).status_code == 204

    again = await signed_in_client.delete(f"{BANS_URL}{bob.id}")
    assert (again.status_code, again.json()) == (404, {"detail": "This user is not banned"})

    assert (await signed_in_client.post(BANS_URL, json={"username": "bob"})).status_code == 201
    lifted = await bob_client.delete(f"{BANS_URL}{user.id}")
    assert (lifted.status_code, lifted.json()) == (404, {"detail": "This user is not banned"})
    assert await row_count(db, UserBan) == 1
