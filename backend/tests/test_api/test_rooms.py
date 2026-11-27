import json
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.room import Room
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository

ROOMS_URL = "/api/v1/rooms/"


async def test_database_refuses_removing_the_owners_membership(db, user):
    chat = await chat_repository.create(db, obj_in={"kind": "room"})
    chat_id = chat.id
    await chat_member_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": user.id, "role": "admin"}
    )
    await room_repository.create(
        db,
        obj_in={"chat_id": chat_id, "name": "general", "visibility": "public", "owner_id": user.id},
    )
    await db.commit()

    with pytest.raises(IntegrityError) as raised:
        await chat_member_repository.remove(db, id=(chat_id, user.id))

    assert raised.value.orig.diag.constraint_name == "fk_rooms_owner_member"


async def room_count(db, name: str) -> int:
    return await db.scalar(select(func.count()).select_from(Room).where(Room.name == name))


@pytest.mark.parametrize("visibility", ["public", "private"])
async def test_create_answers_201_with_the_room_and_makes_the_creator_owner(
    db, user, signed_in_client, visibility
):
    response = await signed_in_client.post(
        ROOMS_URL, json={"name": "general", "description": "Chat", "visibility": visibility}
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"chat_id", "name", "description", "visibility", "owner_id", "owner"}
    assert body["name"] == "general"
    assert body["description"] == "Chat"
    assert body["visibility"] == visibility
    assert body["owner_id"] == user.id
    assert body["owner"] == {"id": user.id, "username": "alice"}
    membership = await chat_member_repository.get(db, (body["chat_id"], user.id))
    assert membership.role == "admin"
    assert (await room_repository.get(db, body["chat_id"])).owner_id == user.id


async def test_empty_description_is_stored_as_an_empty_string(db, signed_in_client):
    response = await signed_in_client.post(ROOMS_URL, json={"name": "general"})

    assert response.status_code == 201
    assert response.json()["description"] == ""
    assert await db.scalar(select(Room.description).where(Room.name == "general")) == ""


async def test_name_is_lowercased_and_taken_in_any_letter_case(db, signed_in_client):
    first = await signed_in_client.post(ROOMS_URL, json={"name": "General"})
    second = await signed_in_client.post(ROOMS_URL, json={"name": "general"})

    assert first.status_code == 201
    assert first.json()["name"] == "general"
    assert second.status_code == 409
    assert second.json()["detail"] == "This room name is taken"
    assert await room_count(db, "general") == 1


@pytest.mark.parametrize("name", ["", "  ", "ab", "a" * 33, "bad name!", "caf\u00e9-room"])
async def test_bad_name_answers_422(db, signed_in_client, name):
    response = await signed_in_client.post(ROOMS_URL, json={"name": name})

    assert response.status_code == 422
    assert (
        response.json()["detail"][0]["msg"]
        == "Room name must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen"
    )


@pytest.mark.parametrize(
    ("description", "message"),
    [
        ("a" * 201, "Description must be at most 200 characters"),
        ("one\ntwo", "Description must be a single line"),
    ],
)
async def test_bad_description_answers_422(signed_in_client, description, message):
    response = await signed_in_client.post(
        ROOMS_URL, json={"name": "general", "description": description}
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == message


async def test_description_of_200_characters_is_accepted(signed_in_client):
    response = await signed_in_client.post(
        ROOMS_URL, json={"name": "general", "description": "a" * 200}
    )

    assert response.status_code == 201


async def test_missing_cookie_answers_401(client):
    response = await client.post(ROOMS_URL, json={"name": "general"})

    assert response.status_code == 401


async def test_creators_open_socket_receives_member_joined_and_is_subscribed_after_commit(
    user, signed_in_client, other_client, ws_connect
):
    socket = await ws_connect(other_client.cookies["session"])
    assert (await socket.recv())["type"] == "websocket.accept"

    response = await signed_in_client.post(ROOMS_URL, json={"name": "general"})

    chat_id = response.json()["chat_id"]
    joined = json.loads((await socket.recv())["text"])
    assert joined["type"] == "member.joined"
    assert set(joined["member"]) == {"chat_id", "user_id", "username", "role", "joined_at"}
    assert joined["member"]["chat_id"] == chat_id
    assert joined["member"]["user_id"] == user.id
    assert joined["member"]["username"] == "alice"
    assert joined["member"]["role"] == "owner"

    posted = await signed_in_client.post(
        f"/api/v1/chats/{chat_id}/messages",
        json={"text": "first", "client_msg_id": str(uuid.uuid4())},
    )
    frame = json.loads((await socket.recv())["text"])
    assert frame["type"] == "message.created"
    assert frame["message"] == posted.json()
    await socket.disconnect()
