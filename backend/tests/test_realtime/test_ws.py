import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

import app.realtime.ws as ws_module
from app.models.chat import Chat
from app.models.user_session import UserSession
from app.realtime import hub as hub_module
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.schemas.events import MessageCreated
from app.schemas.member import MembershipCause
from app.schemas.message import Message
from app.schemas.user import UserRef


async def test_socket_receives_queued_frame_and_unregisters_on_disconnect(
    bob, bob_client, ws_connect
):
    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"
    (connection,) = hub.topics[f"user:{bob.id}"]

    connection.queue.put_nowait('{"probe": 1}')
    frame = await socket.recv()
    assert frame["type"] == "websocket.send"
    assert frame["text"] == '{"probe": 1}'

    await socket.disconnect()
    assert hub.topics == {}
    assert hub.sessions == {}


async def test_socket_is_subscribed_to_the_chats_of_its_user(db, user, bob, bob_client, ws_connect):
    chat = Chat(kind="room")
    db.add(chat)
    await db.flush()
    chat_id = chat.id
    for member in (user, bob):
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": "member"}
        )
    await db.commit()

    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"
    (connection,) = hub.topics[f"user:{bob.id}"]
    assert connection in hub.topics[f"chat:{chat_id}"]

    connection.queue.put_nowait('{"probe": 2}')
    assert (await socket.recv())["text"] == '{"probe": 2}'
    await socket.disconnect()


def message_event(*, chat_id: int, seq: int, author: UserRef, text: str) -> MessageCreated:
    return MessageCreated(
        message=Message(
            chat_id=chat_id,
            seq=seq,
            text=text,
            created_at=datetime.now(UTC),
            author_id=author.id,
            author=author,
            client_msg_id=uuid.uuid4(),
            edited_at=None,
            reply_to_seq=None,
            reply_to=None,
            attachment=None,
        )
    )


async def test_published_event_reaches_only_the_sockets_subscribed_to_its_topic(
    db, user, bob, bob_client, other_client, ws_connect
):
    chat = Chat(kind="room")
    db.add(chat)
    await db.flush()
    chat_id = chat.id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await db.commit()
    author = UserRef(id=bob.id, username=bob.username)

    bob_socket = await ws_connect(bob_client.cookies["session"])
    assert (await bob_socket.recv())["type"] == "websocket.accept"
    alice_socket = await ws_connect(other_client.cookies["session"])
    assert (await alice_socket.recv())["type"] == "websocket.accept"

    text = "hello\nteam 👋"
    hub.publish(f"chat:{chat_id}", message_event(chat_id=chat_id, seq=1, author=author, text=text))
    frame = json.loads((await bob_socket.recv())["text"])
    assert set(frame) == {"type", "message"}
    assert frame["type"] == "message.created"
    assert set(frame["message"]) == {
        "chat_id",
        "seq",
        "text",
        "created_at",
        "author_id",
        "author",
        "client_msg_id",
        "edited_at",
        "reply_to_seq",
        "reply_to",
        "attachment",
        "snippet",
    }
    assert frame["message"]["text"] == text
    assert frame["message"]["author"] == {"id": bob.id, "username": "bob"}

    hub.publish(
        f"user:{user.id}", message_event(chat_id=chat_id, seq=2, author=author, text="later")
    )
    assert json.loads((await alice_socket.recv())["text"])["message"]["seq"] == 2

    await bob_socket.disconnect()
    await alice_socket.disconnect()


async def test_run_after_commit_logs_a_failing_step_instead_of_raising(caplog):
    async def failing() -> None:
        raise RuntimeError("publish blew up")

    with caplog.at_level("WARNING"):
        await hub_module.run_after_commit(failing)

    (record,) = [r for r in caplog.records if r.levelname == "WARNING"]
    assert record.exc_info is not None


async def test_posted_message_is_committed_and_reaches_another_members_socket(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    for member in (user, bob):
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": "member"}
        )
    await db.commit()
    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"

    response = await signed_in_client.post(
        f"/api/v1/chats/{chat_id}/messages",
        json={"text": "hello\nteam 👋", "client_msg_id": str(uuid.uuid4())},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["seq"] == 1
    assert body["author"] == {"id": user.id, "username": "alice"}
    frame = await socket.recv()
    assert frame["type"] == "websocket.send"
    assert json.loads(frame["text"]) == {"type": "message.created", "message": body}
    await socket.disconnect()


async def test_reply_carries_its_live_quote_in_the_answer_and_on_another_members_socket(
    db, user, bob, bob_client, signed_in_client, ws_connect
):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    for member in (user, bob):
        await chat_member_repository.create(
            db, obj_in={"chat_id": chat_id, "user_id": member.id, "role": "member"}
        )
    await db.commit()
    url = f"/api/v1/chats/{chat_id}/messages"
    await signed_in_client.post(
        url, json={"text": "Hello team\nsecond line", "client_msg_id": str(uuid.uuid4())}
    )
    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"

    response = await signed_in_client.post(
        url, json={"text": "answer", "client_msg_id": str(uuid.uuid4()), "reply_to_seq": 1}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["reply_to_seq"] == 1
    assert body["reply_to"] == {
        "seq": 1,
        "author_id": user.id,
        "author": {"id": user.id, "username": "alice"},
        "snippet": "Hello team",
    }
    frame = await socket.recv()
    assert json.loads(frame["text"]) == {"type": "message.created", "message": body}
    await socket.disconnect()


async def test_message_event_is_published_only_after_the_commit(
    db, user, signed_in_client, monkeypatch
):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": user.id, "role": "member"}
    )
    await db.commit()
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

    response = await signed_in_client.post(
        f"/api/v1/chats/{chat_id}/messages",
        json={"text": "hi", "client_msg_id": str(uuid.uuid4())},
    )

    assert response.status_code == 201
    assert calls == ["commit", "publish"]


async def refused(socket) -> bool:
    return (await socket.recv())["type"] == "websocket.close"


async def test_session_deleted_through_the_api_cannot_reconnect(
    signed_in_client, other_client, ws_connect
):
    cookie = other_client.cookies["session"]
    socket = await ws_connect(cookie)
    assert (await socket.recv())["type"] == "websocket.accept"
    items = (await signed_in_client.get("/api/v1/sessions/")).json()["items"]
    other_id = next(item["id"] for item in items if not item["is_current"])

    assert (await signed_in_client.delete(f"/api/v1/sessions/{other_id}")).status_code == 204

    assert (await socket.recv())["code"] == 4401
    assert await refused(await ws_connect(cookie))
    await socket.disconnect()


async def test_logout_committing_between_lookup_and_register_leaves_no_open_socket(
    db, bob_client, ws_connect, monkeypatch
):
    resolve = ws_module.session_service.resolve
    calls: list[int] = []

    async def resolve_then_logout(db, *, token):
        session = await resolve(db, token=token)
        if not calls:
            await ws_module.session_service.logout(db, session=session)
        calls.append(1)
        return session

    monkeypatch.setattr(ws_module.session_service, "resolve", resolve_then_logout)

    assert await refused(await ws_connect(bob_client.cookies["session"]))
    assert hub.sessions == {}


async def test_foreign_origin_is_refused_before_accept(bob_client, ws_connect):
    socket = await ws_connect(bob_client.cookies["session"], origin="http://evil.test")

    assert await refused(socket)


async def test_missing_origin_is_refused_before_accept(bob_client, ws_connect):
    socket = await ws_connect(bob_client.cookies["session"], origin=None)

    assert await refused(socket)


async def test_missing_or_unknown_cookie_is_refused_before_accept(db, ws_connect):
    assert await refused(await ws_connect(None))
    assert await refused(await ws_connect("not-a-session-token"))


async def test_expired_session_cookie_is_refused_before_accept(db, bob, bob_client, ws_connect):
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == bob.id)
        .values(expires_at=datetime(2000, 1, 1, tzinfo=UTC))
    )

    assert await refused(await ws_connect(bob_client.cookies["session"]))


async def test_socket_is_closed_with_4401_when_its_session_expires(db, bob, bob_client, ws_connect):
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == bob.id)
        .values(expires_at=datetime.now(UTC) + timedelta(seconds=0.5))
    )
    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"

    assert (await socket.recv())["code"] == 4401
    await socket.disconnect()


@pytest.mark.parametrize("host", ["localhost:8080", "127.0.0.1:8080"])
async def test_origin_matching_the_host_with_its_port_is_accepted(host, bob_client, ws_connect):
    socket = await ws_connect(bob_client.cookies["session"], origin=f"http://{host}", host=host)

    assert (await socket.recv())["type"] == "websocket.accept"
    await socket.disconnect()


async def test_event_published_between_subscribe_and_accept_arrives_after_accept(
    db, user, bob, bob_client, ws_connect, monkeypatch
):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "member"}
    )
    await db.commit()
    author = UserRef(id=user.id, username=user.username)
    subscribe = hub.subscribe

    def subscribe_then_publish(connection, topic) -> None:
        subscribe(connection, topic)
        if topic == f"chat:{chat_id}":
            hub.publish(topic, message_event(chat_id=chat_id, seq=1, author=author, text="early"))

    monkeypatch.setattr(hub, "subscribe", subscribe_then_publish)

    socket = await ws_connect(bob_client.cookies["session"])

    assert (await socket.recv())["type"] == "websocket.accept"
    assert json.loads((await socket.recv())["text"])["message"]["text"] == "early"
    await socket.disconnect()


async def test_revocation_during_the_handshake_waits_and_then_removes_the_subscription(
    bob, bob_client, ws_connect, monkeypatch
):
    chat_id = 7
    reading, release = asyncio.Event(), asyncio.Event()

    async def slow_readable_chat_ids(db, *, user_id: int) -> list[int]:
        reading.set()
        await release.wait()
        return [chat_id]

    monkeypatch.setattr(ws_module.policy, "readable_chat_ids", slow_readable_chat_ids)
    socket = await ws_connect(bob_client.cookies["session"])
    await asyncio.wait_for(reading.wait(), 2)

    revoke = asyncio.create_task(hub.revoke_membership(bob.id, chat_id, MembershipCause.banned))
    await asyncio.sleep(0.05)
    assert not revoke.done()

    release.set()
    await asyncio.wait_for(revoke, 2)
    assert (await socket.recv())["type"] == "websocket.accept"
    assert json.loads((await socket.recv())["text"]) == {
        "type": "membership.revoked",
        "membership": {"chat_id": chat_id, "cause": "banned"},
    }
    assert f"chat:{chat_id}" not in hub.topics
    await socket.disconnect()


async def test_binary_and_non_json_client_frames_are_ignored(bob, bob_client, ws_connect):
    socket = await ws_connect(bob_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"

    await socket.inbox.put({"type": "websocket.receive", "bytes": b"\x00\x01"})
    await socket.send_text("not json")
    hub.publish(
        f"user:{bob.id}",
        message_event(
            chat_id=1, seq=1, author=UserRef(id=bob.id, username="bob"), text="still here"
        ),
    )

    assert json.loads((await socket.recv())["text"])["message"]["text"] == "still here"
    await socket.disconnect()
