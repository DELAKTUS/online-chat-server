import logging

from sqlalchemy import func, select

from app.models.chat import Chat
from app.models.chat_member import ChatMember
from app.models.dm_pair import DmPair
from app.models.friend_request import FriendRequest
from app.models.friendship import Friendship
from app.realtime.hub import hub
from app.repositories.chat_member import chat_member_repository
from app.repositories.dm_pair import dm_pair_repository
from app.repositories.friendship import friendship_repository
from app.repositories.user_ban import user_ban_repository
from tests.test_api.test_messages import MESSAGES_URL, payload
from tests.test_api.test_presence import send_activity
from tests.test_api.test_room_invitations import assert_nothing_pending
from tests.test_api.test_room_membership import next_event, open_socket
from tests.test_repositories.test_friendship import ordered

REQUESTS_URL = "/api/v1/friend-requests/"


async def request_count(db) -> int:
    return await db.scalar(select(func.count()).select_from(FriendRequest))


def expected_body(request_id: int, sender, recipient, text: str | None) -> dict:
    return {
        "id": request_id,
        "sender_id": sender.id,
        "sender": {"id": sender.id, "username": sender.username},
        "recipient_id": recipient.id,
        "recipient": {"id": recipient.id, "username": recipient.username},
        "text": text,
    }


async def test_a_request_reaches_both_users_sockets_and_nobody_elses(
    user, bob, carol, signed_in_client, bob_client, carol_client, ws_connect
):
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_tab_1 = await open_socket(ws_connect, bob_client)
    bob_tab_2 = await open_socket(ws_connect, bob_client)
    carol_socket = await open_socket(ws_connect, carol_client)

    response = await signed_in_client.post(REQUESTS_URL, json={"username": "Bob", "text": "hi"})

    assert response.status_code == 201
    body = response.json()
    assert body == expected_body(body["id"], user, bob, "hi")
    for socket in (alice_socket, bob_tab_1, bob_tab_2):
        assert await next_event(socket) == {
            "type": "friend_request.created",
            "friend_request": body,
        }
    await assert_nothing_pending(carol_socket, carol.id)
    for socket in (alice_socket, bob_tab_1, bob_tab_2, carol_socket):
        await socket.disconnect()


async def test_both_users_list_the_pending_request_and_a_stranger_sees_none(
    user, bob, signed_in_client, bob_client, carol_client
):
    created = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})
    body = created.json()

    assert (await signed_in_client.get(REQUESTS_URL)).json() == [body]
    assert (await bob_client.get(REQUESTS_URL)).json() == [body]
    assert (await carol_client.get(REQUESTS_URL)).json() == []
    assert body == expected_body(body["id"], user, bob, None)


async def test_sending_to_yourself_answers_422(db, signed_in_client):
    for name in ("alice", "ALICE"):
        response = await signed_in_client.post(REQUESTS_URL, json={"username": name})

        assert response.status_code == 422
        assert response.json() == {"detail": "You cannot add yourself"}
    assert await request_count(db) == 0


async def test_an_unknown_username_answers_404(db, signed_in_client):
    response = await signed_in_client.post(REQUESTS_URL, json={"username": "nobody"})

    assert response.status_code == 404
    assert response.json() == {"detail": 'No user named "nobody"'}
    assert await request_count(db) == 0


async def test_a_second_request_in_the_same_direction_answers_409(db, bob, signed_in_client):
    first = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    second = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    assert second.status_code == 409
    assert second.json() == {"detail": "A friend request to bob is already pending"}
    assert (await signed_in_client.get(REQUESTS_URL)).json() == [first.json()]
    assert await request_count(db) == 1


async def test_a_failing_publish_is_logged_and_the_request_stays(
    db, signed_in_client, bob, monkeypatch, caplog
):
    def broken(*args) -> None:
        raise RuntimeError("hub down")

    monkeypatch.setattr(hub, "publish", broken)

    with caplog.at_level(logging.WARNING):
        response = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    assert response.status_code == 201
    assert response.json()["recipient_id"] == bob.id
    assert "Post-commit step failed" in caplog.text
    assert await request_count(db) == 1


async def test_blank_text_is_stored_and_returned_as_null(db, signed_in_client, bob):
    response = await signed_in_client.post(REQUESTS_URL, json={"username": "bob", "text": "   "})

    assert response.status_code == 201
    assert response.json()["text"] is None
    assert (await db.scalar(select(FriendRequest.text))) is None


async def test_text_over_500_characters_answers_422(db, signed_in_client, bob):
    response = await signed_in_client.post(
        REQUESTS_URL, json={"username": "bob", "text": "x" * 501}
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Message is too long (max 500 characters)"
    assert await request_count(db) == 0


def request_url(request_id: int) -> str:
    return f"{REQUESTS_URL}{request_id}"


async def send_request(client, username: str) -> int:
    response = await client.post(REQUESTS_URL, json={"username": username})
    assert response.status_code == 201
    return response.json()["id"]


async def test_the_recipient_declines_and_both_sockets_hear_only_the_id(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, ws_connect
):
    request_id = await send_request(signed_in_client, "bob")
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    carol_socket = await open_socket(ws_connect, carol_client)

    response = await bob_client.delete(request_url(request_id))

    assert response.status_code == 204
    assert await request_count(db) == 0
    for socket in (alice_socket, bob_socket):
        assert await next_event(socket) == {
            "type": "friend_request.deleted",
            "friend_request": {"id": request_id},
        }
    await assert_nothing_pending(carol_socket, carol.id)
    assert (await signed_in_client.get(REQUESTS_URL)).json() == []
    assert (await bob_client.get(REQUESTS_URL)).json() == []
    for socket in (alice_socket, bob_socket, carol_socket):
        await socket.disconnect()


async def test_the_sender_cancels_and_both_sockets_hear_it(
    db, bob, signed_in_client, bob_client, ws_connect
):
    request_id = await send_request(signed_in_client, "bob")
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)

    response = await signed_in_client.delete(request_url(request_id))

    assert response.status_code == 204
    assert await request_count(db) == 0
    for socket in (alice_socket, bob_socket):
        assert await next_event(socket) == {
            "type": "friend_request.deleted",
            "friend_request": {"id": request_id},
        }
        await socket.disconnect()


async def test_a_stranger_gets_404_and_the_request_stays(db, bob, signed_in_client, carol_client):
    request_id = await send_request(signed_in_client, "bob")

    response = await carol_client.delete(request_url(request_id))

    assert response.status_code == 404
    assert response.json() == {"detail": "This friend request no longer exists"}
    assert await request_count(db) == 1


async def test_a_second_delete_answers_404(bob, signed_in_client, bob_client):
    request_id = await send_request(signed_in_client, "bob")
    assert (await bob_client.delete(request_url(request_id))).status_code == 204

    response = await bob_client.delete(request_url(request_id))

    assert response.status_code == 404
    assert response.json() == {"detail": "This friend request no longer exists"}


async def test_after_a_decline_the_sender_can_send_again(bob, signed_in_client, bob_client):
    request_id = await send_request(signed_in_client, "bob")
    await bob_client.delete(request_url(request_id))

    response = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    assert response.status_code == 201


async def test_a_failing_publish_on_decline_is_logged_and_the_row_stays_deleted(
    db, bob, signed_in_client, bob_client, monkeypatch, caplog
):
    request_id = await send_request(signed_in_client, "bob")

    def broken(*args) -> None:
        raise RuntimeError("hub down")

    monkeypatch.setattr(hub, "publish", broken)

    with caplog.at_level(logging.WARNING):
        response = await bob_client.delete(request_url(request_id))

    assert response.status_code == 204
    assert "Post-commit step failed" in caplog.text
    assert await request_count(db) == 0


async def test_a_send_to_someone_who_banned_you_answers_403(db, user, bob, signed_in_client):
    await user_ban_repository.create(db, obj_in={"banner_id": bob.id, "banned_id": user.id})
    await db.commit()

    response = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    assert response.status_code == 403
    assert response.json() == {"detail": "You cannot send a friend request to this user"}
    assert await request_count(db) == 0


async def test_a_send_to_someone_you_banned_answers_the_same_403(db, user, bob, signed_in_client):
    await user_ban_repository.create(db, obj_in={"banner_id": user.id, "banned_id": bob.id})
    await db.commit()

    response = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    assert response.status_code == 403
    assert response.json() == {"detail": "You cannot send a friend request to this user"}
    assert await request_count(db) == 0


async def test_a_send_to_a_friend_answers_409(db, user, bob, signed_in_client):
    await friendship_repository.create(db, obj_in=ordered(user, bob))
    await db.commit()

    response = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    assert response.status_code == 409
    assert response.json() == {"detail": "You are already friends with bob"}
    assert await request_count(db) == 0


async def test_a_crossing_request_is_refused_and_never_auto_accepts(
    db, user, bob, signed_in_client, bob_client
):
    first = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    again = await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})
    crossing = await bob_client.post(REQUESTS_URL, json={"username": "alice"})

    assert again.status_code == 409
    assert again.json() == {"detail": "A friend request to bob is already pending"}
    assert crossing.status_code == 409
    assert crossing.json() == {"detail": "alice has already sent you a friend request"}
    assert (await signed_in_client.get(REQUESTS_URL)).json() == [first.json()]
    assert await request_count(db) == 1
    assert not await friendship_repository.exists_pair(db, user_a=user.id, user_b=bob.id)


async def test_the_404_and_422_come_before_the_pair_refusals(db, user, bob, signed_in_client):
    await user_ban_repository.create(db, obj_in={"banner_id": bob.id, "banned_id": user.id})
    await db.commit()

    unknown = await signed_in_client.post(REQUESTS_URL, json={"username": "nobody"})
    yourself = await signed_in_client.post(REQUESTS_URL, json={"username": "alice"})

    assert unknown.status_code == 404
    assert yourself.status_code == 422


async def test_a_send_takes_the_pair_lock_before_it_writes(
    db, user, bob, signed_in_client, monkeypatch
):
    taken = []
    lock_pair = friendship_repository.lock_pair

    async def spy(db, *, user_a, user_b):
        taken.append((user_a, user_b, await request_count(db)))
        await lock_pair(db, user_a=user_a, user_b=user_b)

    monkeypatch.setattr(friendship_repository, "lock_pair", spy)

    await signed_in_client.post(REQUESTS_URL, json={"username": "bob"})

    assert taken == [(user.id, bob.id, 0)]


def accept_url(request_id: int) -> str:
    return f"{request_url(request_id)}/accept"


async def row_count(db, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def dialog_id(db, a, b) -> int:
    pair = await dm_pair_repository.get(db, (min(a.id, b.id), max(a.id, b.id)))
    return pair.chat_id


async def befriend(db, sender_client, recipient_client, sender, recipient) -> int:
    request_id = await send_request(sender_client, recipient.username)
    assert (await recipient_client.post(accept_url(request_id))).status_code == 204
    return await dialog_id(db, sender, recipient)


async def events_by_type(socket, count: int) -> dict[str, dict]:
    events = [await next_event(socket) for _ in range(count)]
    return {event["type"]: event for event in events}


async def test_the_recipient_accepts_and_both_users_get_the_friendship_and_the_dialog(
    db, user, bob, carol, signed_in_client, bob_client, carol_client, ws_connect
):
    request_id = await send_request(signed_in_client, "bob")
    alice_socket = await open_socket(ws_connect, signed_in_client)
    bob_socket = await open_socket(ws_connect, bob_client)
    carol_socket = await open_socket(ws_connect, carol_client)
    await send_activity(bob_socket)
    assert (await next_event(bob_socket))["type"] == "presence.changed"

    response = await bob_client.post(accept_url(request_id))

    assert response.status_code == 204
    chat_id = await dialog_id(db, user, bob)
    assert await request_count(db) == 0
    assert await row_count(db, Friendship) == 1
    assert await row_count(db, DmPair) == 1
    assert await db.scalar(select(Chat.kind).where(Chat.id == chat_id)) == "dm"
    members = list(await db.execute(select(ChatMember.user_id, ChatMember.role)))
    assert sorted(members) == sorted([(user.id, "member"), (bob.id, "member")])
    deleted = {"type": "friend_request.deleted", "friend_request": {"id": request_id}}
    alice_events = await events_by_type(alice_socket, 2)
    bob_events = await events_by_type(bob_socket, 2)
    assert alice_events["friend_request.deleted"] == deleted
    assert bob_events["friend_request.deleted"] == deleted
    assert alice_events["friendship.created"] == {
        "type": "friendship.created",
        "friendship": {
            "chat_id": chat_id,
            "partner": {"id": bob.id, "username": "bob", "status": "online"},
        },
    }
    assert bob_events["friendship.created"] == {
        "type": "friendship.created",
        "friendship": {
            "chat_id": chat_id,
            "partner": {"id": user.id, "username": "alice", "status": "offline"},
        },
    }
    await assert_nothing_pending(carol_socket, carol.id)
    posted = await signed_in_client.post(MESSAGES_URL.format(chat_id=chat_id), json=payload("hi"))
    assert posted.status_code == 201
    assert (await next_event(bob_socket))["message"]["text"] == "hi"
    for socket in (alice_socket, bob_socket, carol_socket):
        await socket.disconnect()


async def test_accept_by_anyone_but_the_recipient_or_twice_or_unknown_answers_404(
    db, user, bob, carol, signed_in_client, bob_client, carol_client
):
    request_id = await send_request(signed_in_client, "bob")

    for client in (carol_client, signed_in_client):
        response = await client.post(accept_url(request_id))
        assert response.status_code == 404
        assert response.json() == {"detail": "This friend request no longer exists"}
    assert await request_count(db) == 1
    assert await row_count(db, Friendship) == 0
    assert (await bob_client.post(accept_url(request_id))).status_code == 204
    for url in (accept_url(request_id), accept_url(999999)):
        response = await bob_client.post(url)
        assert response.status_code == 404
        assert response.json() == {"detail": "This friend request no longer exists"}
    assert await row_count(db, DmPair) == 1


async def test_a_failing_publish_on_accept_is_logged_and_the_friendship_stays(
    db, user, bob, signed_in_client, bob_client, monkeypatch, caplog
):
    request_id = await send_request(signed_in_client, "bob")

    def broken(*args) -> None:
        raise RuntimeError("hub down")

    monkeypatch.setattr(hub, "publish", broken)

    with caplog.at_level(logging.WARNING):
        response = await bob_client.post(accept_url(request_id))

    assert response.status_code == 204
    assert "Post-commit step failed" in caplog.text
    assert await row_count(db, Friendship) == 1
    assert await row_count(db, DmPair) == 1


async def test_befriending_again_reuses_the_dialog_with_its_history_and_members(
    db, user, bob, signed_in_client, bob_client
):
    chat_id = await befriend(db, signed_in_client, bob_client, user, bob)
    posted = await signed_in_client.post(
        MESSAGES_URL.format(chat_id=chat_id), json=payload("first")
    )
    assert posted.status_code == 201
    await friendship_repository.remove(db, id=(min(user.id, bob.id), max(user.id, bob.id)))
    await db.commit()

    assert await befriend(db, signed_in_client, bob_client, user, bob) == chat_id

    history = await bob_client.get(MESSAGES_URL.format(chat_id=chat_id))
    assert [item["text"] for item in history.json()["items"]] == ["first"]
    assert sorted(await chat_member_repository.user_ids(db, chat_id=chat_id)) == sorted(
        [user.id, bob.id]
    )
    assert await row_count(db, DmPair) == 1
    assert await row_count(db, Friendship) == 1


async def test_accept_under_a_ban_answers_403_and_writes_nothing(
    db, user, bob, signed_in_client, bob_client
):
    request_id = await send_request(signed_in_client, "bob")
    await user_ban_repository.create(db, obj_in={"banner_id": bob.id, "banned_id": user.id})
    await db.commit()

    response = await bob_client.post(accept_url(request_id))

    assert response.status_code == 403
    assert response.json() == {"detail": "You cannot accept this friend request"}
    assert await request_count(db) == 1
    assert await row_count(db, Friendship) == 0
    assert await row_count(db, DmPair) == 0
    assert await row_count(db, Chat) == 0
