from datetime import timedelta

from sqlalchemy import func

from app.realtime.hub import hub
from app.repositories.user import user_repository
from app.repositories.user_session import user_session_repository

SESSIONS_URL = "/api/v1/sessions/"


async def test_list_marks_exactly_the_requesting_session_as_current(signed_in_client, other_client):
    mine = (await signed_in_client.get(SESSIONS_URL)).json()
    theirs = (await other_client.get(SESSIONS_URL)).json()

    assert (mine["total"], mine["page"], mine["pages"], mine["size"]) == (2, 1, 1, 2)
    assert [item["is_current"] for item in mine["items"]] == [False, True]
    assert [item["is_current"] for item in theirs["items"]] == [True, False]


async def test_list_orders_newest_first(signed_in_client, other_client):
    items = (await other_client.get(SESSIONS_URL)).json()["items"]

    assert items[0]["id"] > items[1]["id"]


async def test_single_sign_in_shows_one_current_row_with_label_ip_and_times(signed_in_client):
    body = (await signed_in_client.get(SESSIONS_URL)).json()

    assert body["total"] == 1
    item = body["items"][0]
    assert item["is_current"] is True
    assert item["client_label"]
    assert item["ip"] == "127.0.0.1"
    assert item["created_at"]
    assert item["expires_at"]
    assert not {"token_hash", "user_id"} & item.keys()


async def test_list_omits_expired_and_other_users_sessions(signed_in_client, db, user):
    bob = await user_repository.create(
        db, obj_in={"email": "bob@example.com", "username": "bob", "password_hash": "x"}
    )
    await user_session_repository.create(
        db,
        obj_in={
            "user_id": bob.id,
            "token_hash": "b" * 64,
            "client_label": "Bob browser",
            "ip": None,
            "expires_at": func.now() + timedelta(days=1),
        },
    )
    await user_session_repository.create(
        db,
        obj_in={
            "user_id": user.id,
            "token_hash": "e" * 64,
            "client_label": "Expired browser",
            "ip": None,
            "expires_at": func.now() - timedelta(seconds=1),
        },
    )
    await db.commit()

    body = (await signed_in_client.get(SESSIONS_URL)).json()

    assert body["total"] == 1
    assert {item["client_label"] for item in body["items"]}.isdisjoint(
        {"Bob browser", "Expired browser"}
    )


async def test_list_without_cookie_is_refused(client):
    response = await client.get(SESSIONS_URL)

    assert response.status_code == 401


async def test_list_pages_by_offset(signed_in_client, other_client):
    response = await signed_in_client.get(SESSIONS_URL, params={"skip": 1, "limit": 1})

    body = response.json()
    assert (body["size"], body["page"], body["pages"], body["total"]) == (1, 2, 2, 2)
    assert body["items"][0]["is_current"] is True


async def open_socket(ws_connect, client):
    socket = await ws_connect(client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"
    return socket


async def session_ids(client) -> tuple[int, int]:
    items = (await client.get(SESSIONS_URL)).json()["items"]
    current = next(item["id"] for item in items if item["is_current"])
    other = next(item["id"] for item in items if not item["is_current"])
    return current, other


async def test_deleting_another_session_closes_only_its_sockets(
    signed_in_client, other_client, ws_connect
):
    mine = await open_socket(ws_connect, signed_in_client)
    theirs = await open_socket(ws_connect, other_client)
    current_id, other_id = await session_ids(signed_in_client)

    response = await signed_in_client.delete(f"{SESSIONS_URL}{other_id}")

    assert response.status_code == 204
    closed = await theirs.recv()
    assert (closed["type"], closed["code"]) == ("websocket.close", 4401)
    ids = [item["id"] for item in (await signed_in_client.get(SESSIONS_URL)).json()["items"]]
    assert ids == [current_id]
    (connection,) = hub.sessions[current_id]
    connection.queue.put_nowait('{"probe": 1}')
    assert (await mine.recv())["text"] == '{"probe": 1}'
    await mine.disconnect()
    await theirs.disconnect()


async def test_deleting_the_current_session_signs_it_out_and_closes_its_sockets(
    signed_in_client, other_client, ws_connect
):
    mine = await open_socket(ws_connect, signed_in_client)
    current_id, _ = await session_ids(signed_in_client)

    response = await signed_in_client.delete(f"{SESSIONS_URL}{current_id}")

    assert response.status_code == 204
    assert (await mine.recv())["code"] == 4401
    assert (await signed_in_client.get(SESSIONS_URL)).status_code == 401
    await mine.disconnect()


async def test_deleting_another_users_session_is_a_404_and_closes_nothing(
    signed_in_client, bob_client, ws_connect
):
    bobs = await open_socket(ws_connect, bob_client)
    bob_session_id = (await bob_client.get(SESSIONS_URL)).json()["items"][0]["id"]

    response = await signed_in_client.delete(f"{SESSIONS_URL}{bob_session_id}")

    assert response.status_code == 404
    (connection,) = hub.sessions[bob_session_id]
    assert not connection.closing
    assert len((await bob_client.get(SESSIONS_URL)).json()["items"]) == 1
    await bobs.disconnect()


async def test_deleting_an_unknown_session_is_a_404(signed_in_client):
    response = await signed_in_client.delete(f"{SESSIONS_URL}999999")

    assert response.status_code == 404


async def test_deleting_a_session_without_cookie_is_refused(client):
    response = await client.delete(f"{SESSIONS_URL}1")

    assert response.status_code == 401
