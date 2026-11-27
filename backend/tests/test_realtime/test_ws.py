import json
import uuid
from datetime import UTC, datetime

from app.models.chat import Chat
from app.realtime import hub as hub_module
from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.schemas.events import MessageCreated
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
