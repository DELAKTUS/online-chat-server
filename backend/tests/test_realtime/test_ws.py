from app.realtime.hub import hub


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
