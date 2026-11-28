import json
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.room import Room
from app.repositories.chat import chat_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository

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

    assert raised.value.orig.diag.constraint_name == "fk_rooms_owner_admin"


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
    room = await room_repository.get(db, body["chat_id"])
    assert room.owner_id == user.id
    assert room.owner_role == "admin"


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


async def make_room(client, name: str, description: str = "", visibility: str = "public") -> int:
    response = await client.post(
        ROOMS_URL, json={"name": name, "description": description, "visibility": visibility}
    )
    assert response.status_code == 201
    return response.json()["chat_id"]


async def test_catalog_lists_public_rooms_by_name_and_never_a_private_one(signed_in_client):
    await make_room(signed_in_client, "zeta", "Last")
    await make_room(signed_in_client, "hidden", "secret plans", "private")
    await make_room(signed_in_client, "alpha")
    await make_room(signed_in_client, "mid")

    response = await signed_in_client.get(ROOMS_URL)

    assert response.status_code == 200
    body = response.json()
    assert [room["name"] for room in body["items"]] == ["alpha", "mid", "zeta"]
    assert body["total"] == 3
    assert body["items"][2]["description"] == "Last"
    assert set(body["items"][0]) == {
        "chat_id",
        "name",
        "description",
        "visibility",
        "owner_id",
        "owner",
        "member_count",
        "is_member",
        "is_banned",
    }
    for q in ["hidden", "secret"]:
        searched = await signed_in_client.get(ROOMS_URL, params={"q": q})
        assert searched.json()["total"] == 0
        assert searched.json()["items"] == []


async def test_member_count_includes_the_owner_and_each_joined_member(db, signed_in_client, bob):
    busy = await make_room(signed_in_client, "busy")
    await make_room(signed_in_client, "quiet")
    await chat_member_repository.create(
        db, obj_in={"chat_id": busy, "user_id": bob.id, "role": "member"}
    )
    await db.commit()

    response = await signed_in_client.get(ROOMS_URL)

    assert {room["name"]: room["member_count"] for room in response.json()["items"]} == {
        "busy": 2,
        "quiet": 1,
    }


async def test_rows_carry_the_callers_member_and_banned_flags(
    db, user, bob, signed_in_client, bob_client
):
    joined = await make_room(signed_in_client, "joined")
    banned = await make_room(signed_in_client, "banned")
    await make_room(signed_in_client, "stranger")
    await chat_member_repository.create(
        db, obj_in={"chat_id": joined, "user_id": bob.id, "role": "member"}
    )
    await room_ban_repository.create(
        db, obj_in={"chat_id": banned, "user_id": bob.id, "banned_by": user.id}
    )
    await db.commit()

    response = await bob_client.get(ROOMS_URL)

    flags = {
        room["name"]: (room["is_member"], room["is_banned"]) for room in response.json()["items"]
    }
    assert flags == {"joined": (True, False), "banned": (False, True), "stranger": (False, False)}


@pytest.mark.parametrize(
    ("q", "names"),
    [
        ("ENG", ["engineering", "talks"]),
        ("  ENG  ", ["engineering", "talks"]),
        ("50%", ["uptime"]),
        ("a_b", ["letters"]),
        ("", ["engineering", "letters", "talks", "uptime", "volume"]),
        ("   ", ["engineering", "letters", "talks", "uptime", "volume"]),
        ("nothing-like-this", []),
    ],
)
async def test_search_matches_name_and_description_literally_ignoring_case(
    signed_in_client, q, names
):
    await make_room(signed_in_client, "engineering")
    await make_room(signed_in_client, "talks", "An Eng meetup")
    await make_room(signed_in_client, "uptime", "we promise 50% uptime")
    await make_room(signed_in_client, "volume", "we serve 500 requests")
    await make_room(signed_in_client, "letters", "a_b is literal, axb is not")

    response = await signed_in_client.get(ROOMS_URL, params={"q": q})

    assert response.status_code == 200
    assert [room["name"] for room in response.json()["items"]] == names


async def test_search_text_of_101_characters_answers_422_and_100_is_accepted(signed_in_client):
    too_long = await signed_in_client.get(ROOMS_URL, params={"q": "a" * 101})
    at_limit = await signed_in_client.get(ROOMS_URL, params={"q": "a" * 100})

    assert too_long.status_code == 422
    assert at_limit.status_code == 200


async def test_catalog_pages_with_the_standard_envelope(signed_in_client):
    for name in ["alpha", "beta", "gamma"]:
        await make_room(signed_in_client, name)

    second = (await signed_in_client.get(ROOMS_URL, params={"skip": 1, "limit": 1})).json()
    past_the_end = (await signed_in_client.get(ROOMS_URL, params={"skip": 10})).json()

    assert [room["name"] for room in second["items"]] == ["beta"]
    assert (second["size"], second["page"], second["pages"], second["total"]) == (1, 2, 3, 3)
    assert past_the_end["items"] == []
    assert past_the_end["total"] == 3


@pytest.mark.parametrize("limit", [0, 101])
async def test_catalog_limit_out_of_range_answers_422(signed_in_client, limit):
    response = await signed_in_client.get(ROOMS_URL, params={"limit": limit})

    assert response.status_code == 422


async def test_empty_catalog_answers_total_0_and_one_page(signed_in_client):
    response = await signed_in_client.get(ROOMS_URL)

    assert response.json() == {"items": [], "total": 0, "page": 1, "size": 0, "pages": 1}


async def test_catalog_without_a_cookie_answers_401(client):
    response = await client.get(ROOMS_URL)

    assert response.status_code == 401
