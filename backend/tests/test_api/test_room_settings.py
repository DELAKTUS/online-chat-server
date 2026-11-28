import json

import pytest

from app.realtime.hub import hub
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from tests.test_api.test_room_invitations import (
    add_member,
    assert_nothing_pending,
    invitation_count,
    invite_url,
)
from tests.test_api.test_room_membership import (
    ROOMS_URL,
    make_room,
    next_event,
    open_socket,
)


def settings_url(chat_id: int) -> str:
    return f"{ROOMS_URL}{chat_id}"


def settings(name: str = "core-team", description: str = "", visibility: str = "public") -> dict:
    return {"name": name, "description": description, "visibility": visibility}


async def test_the_owner_saves_all_three_and_every_member_hears_it_live(
    db, user, bob, carol, dave, signed_in_client, bob_client, carol_client, dave_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "general")
    await add_member(db, chat_id, bob.id)
    await add_member(db, chat_id, carol.id)
    sockets = [
        await open_socket(ws_connect, signed_in_client),
        await open_socket(ws_connect, bob_client),
        await open_socket(ws_connect, carol_client),
    ]

    response = await signed_in_client.put(
        settings_url(chat_id), json=settings("Core-Team", "x", "private")
    )

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "chat_id": chat_id,
        "name": "core-team",
        "description": "x",
        "visibility": "private",
        "owner_id": user.id,
        "owner": {"id": user.id, "username": "alice"},
    }
    for socket in sockets:
        assert await next_event(socket) == {"type": "room.updated", "room": body}
    assert await chat_member_repository.exists(db, chat_id=chat_id, user_id=bob.id)
    assert await chat_member_repository.exists(db, chat_id=chat_id, user_id=carol.id)
    catalog = await dave_client.get(ROOMS_URL)
    assert chat_id not in [room["chat_id"] for room in catalog.json()["items"]]
    join = await dave_client.post(f"{ROOMS_URL}{chat_id}/join")
    assert join.status_code == 403
    assert join.json()["detail"] == "This room can be joined only by invitation"
    for socket in sockets:
        await socket.disconnect()


async def test_switching_to_public_deletes_pending_invitations_and_tells_the_invitees(
    db, carol, dave, signed_in_client, carol_client, dave_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    for username in ("carol", "dave"):
        assert (
            await signed_in_client.post(invite_url(chat_id), json={"username": username})
        ).status_code == 201
    carol_socket = await open_socket(ws_connect, carol_client)
    dave_socket = await open_socket(ws_connect, dave_client)

    response = await signed_in_client.put(settings_url(chat_id), json=settings())

    assert response.status_code == 200
    assert await invitation_count(db) == 0
    for socket in (carol_socket, dave_socket):
        assert await next_event(socket) == {
            "type": "invitation.deleted",
            "invitation": {"chat_id": chat_id},
        }
    await carol_socket.disconnect()
    await dave_socket.disconnect()


async def test_a_private_to_private_save_keeps_the_invitations(
    db, carol, signed_in_client, carol_client, ws_connect
):
    chat_id = await make_room(signed_in_client, "core-team", "private")
    await signed_in_client.post(invite_url(chat_id), json={"username": "carol"})
    carol_socket = await open_socket(ws_connect, carol_client)

    response = await signed_in_client.put(
        settings_url(chat_id), json=settings(description="renamed", visibility="private")
    )

    assert response.status_code == 200
    assert await invitation_count(db) == 1
    await assert_nothing_pending(carol_socket, carol.id)
    await carol_socket.disconnect()


async def test_a_name_taken_by_another_room_answers_409_and_changes_nothing(
    signed_in_client, bob_client
):
    first = await make_room(signed_in_client, "general")
    second = await make_room(bob_client, "random")

    response = await bob_client.put(settings_url(second), json=settings("general", "new"))

    assert response.status_code == 409
    assert response.json()["detail"] == "This room name is taken"
    rooms = {
        room["chat_id"]: room for room in (await signed_in_client.get(ROOMS_URL)).json()["items"]
    }
    assert rooms[second]["name"] == "random"
    assert rooms[second]["description"] == ""
    assert rooms[first]["name"] == "general"


async def test_saving_the_rooms_own_name_answers_200(signed_in_client):
    chat_id = await make_room(signed_in_client, "general")

    response = await signed_in_client.put(settings_url(chat_id), json=settings("general", "x"))

    assert response.status_code == 200
    assert response.json()["description"] == "x"


async def test_an_admin_and_a_member_get_403(
    db, bob, carol, signed_in_client, bob_client, carol_client
):
    chat_id = await make_room(signed_in_client, "general")
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": bob.id, "role": "admin"}
    )
    await add_member(db, chat_id, carol.id)

    for client in (bob_client, carol_client):
        response = await client.put(settings_url(chat_id), json=settings("hijacked"))
        assert response.status_code == 403
        assert response.json()["detail"] == "Only the owner can change room settings"
    rooms = (await signed_in_client.get(ROOMS_URL)).json()["items"]
    assert [room["name"] for room in rooms] == ["general"]


async def test_a_missing_room_and_a_dm_chat_answer_404(db, signed_in_client):
    dm = await chat_repository.create(db, obj_in={"kind": "dm"})
    dm_id = dm.id
    await db.commit()

    for chat_id in (999999, dm_id):
        response = await signed_in_client.put(settings_url(chat_id), json=settings())
        assert response.status_code == 404
        assert response.json()["detail"] == "Room not found"


@pytest.mark.parametrize(
    "body",
    [
        {"name": "general", "description": ""},
        {"name": "general", "visibility": "public"},
        {"description": "", "visibility": "public"},
        settings(""),
        settings("general", "x" * 201),
        settings("general", "a" + "\n" + "b"),
        settings("general", "", "hidden"),
    ],
)
async def test_an_incomplete_or_invalid_body_answers_422(signed_in_client, body):
    chat_id = await make_room(signed_in_client, "general")

    response = await signed_in_client.put(settings_url(chat_id), json=body)

    assert response.status_code == 422


async def test_an_empty_description_saves_as_an_empty_string(signed_in_client):
    chat_id = await make_room(signed_in_client, "general")
    await signed_in_client.put(settings_url(chat_id), json=settings("general", "x"))

    response = await signed_in_client.put(settings_url(chat_id), json=settings("general", ""))

    assert response.status_code == 200
    assert response.json()["description"] == ""


async def test_the_description_limit_counts_characters_not_bytes(signed_in_client):
    chat_id = await make_room(signed_in_client, "general")

    accepted = await signed_in_client.put(
        settings_url(chat_id), json=settings("general", "é" * 200)
    )
    refused = await signed_in_client.put(settings_url(chat_id), json=settings("general", "é" * 201))

    assert accepted.status_code == 200
    assert refused.status_code == 422


async def test_room_updated_is_published_only_after_the_commit(db, signed_in_client, monkeypatch):
    chat_id = await make_room(signed_in_client, "general")
    calls: list[str] = []
    commit, publish = db.commit, hub.publish

    async def spy_commit() -> None:
        calls.append("commit")
        await commit()

    def spy_publish(topic, event, **keywords) -> None:
        calls.append("publish")
        publish(topic, event, **keywords)

    monkeypatch.setattr(db, "commit", spy_commit)
    monkeypatch.setattr(hub, "publish", spy_publish)

    response = await signed_in_client.put(settings_url(chat_id), json=settings("general", "x"))

    assert response.status_code == 200
    assert calls == ["commit", "publish"]


async def test_a_save_writes_no_message_and_no_notice(db, signed_in_client):
    chat_id = await make_room(signed_in_client, "general")

    await signed_in_client.put(settings_url(chat_id), json=settings("general", "x"))

    assert await chat_repository.last_seq(db, chat_id=chat_id) == 0
