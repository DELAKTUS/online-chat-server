from app.models.chat import Chat
from app.realtime.hub import hub
from app.repositories.chat_member import chat_member_repository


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
