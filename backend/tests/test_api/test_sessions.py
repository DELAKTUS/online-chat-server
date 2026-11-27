from datetime import timedelta

from sqlalchemy import func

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
