import logging
from datetime import timedelta

import pytest
from sqlalchemy import event, func, select, update

from app.core.rate_limit import RateLimiter
from app.models.user import User
from app.models.user_session import UserSession
from app.models.username import RegisteredUsername
from app.realtime.hub import hub
from app.repositories.room import room_repository
from app.repositories.user import user_repository
from app.services.auth import auth_service
from tests.test_api.test_room_delete import row_counts
from tests.test_api.test_room_files import PNG, send_with_file
from tests.test_api.test_room_membership import ROOMS_URL, make_room, next_event, open_socket

ME_URL = "/api/v1/users/me"
PASSWORD_URL = "/api/v1/users/me/password"
LOGIN_URL = "/api/v1/auth/login"
OLD_PASSWORD = "correct-horse-battery"
NEW_PASSWORD = "tr0ub4dor-and-3"


async def _sign_in(client, password):
    return await client.post(LOGIN_URL, json={"email": "alice@example.com", "password": password})


async def test_me_returns_the_signed_in_user(signed_in_client):
    response = await signed_in_client.get(ME_URL)

    assert response.status_code == 200
    assert response.json()["username"] == "alice"


async def test_me_returns_a_reserved_username(signed_in_client, user, db):
    db.add(RegisteredUsername(username="admin"))
    await db.flush()
    user.username = "admin"
    await db.flush()

    response = await signed_in_client.get(ME_URL)

    assert response.status_code == 200
    assert response.json()["username"] == "admin"


async def test_me_without_cookie_is_refused(client):
    response = await client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_me_with_unknown_token_is_refused(client):
    response = await client.get(ME_URL, headers={"Cookie": "session=bogus"})

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


@pytest.mark.parametrize(
    "expires_at",
    [func.now() - timedelta(seconds=1), func.now()],
    ids=["past", "exactly-now"],
)
async def test_me_with_expired_session_is_refused(signed_in_client, db, expires_at):
    await db.execute(update(UserSession).values(expires_at=expires_at))

    response = await signed_in_client.get(ME_URL)

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_change_password_with_wrong_current_is_forbidden_and_changes_nothing(
    signed_in_client,
):
    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": "wrong-password", "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "Current password is incorrect"}
    assert (await _sign_in(signed_in_client, OLD_PASSWORD)).status_code == 200
    assert (await _sign_in(signed_in_client, NEW_PASSWORD)).status_code == 401


async def test_change_password_shorter_than_eight_characters_is_refused(signed_in_client):
    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": "1234567"}
    )

    assert response.status_code == 422
    assert (await _sign_in(signed_in_client, OLD_PASSWORD)).status_code == 200


async def test_change_password_switches_which_password_signs_in(signed_in_client):
    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 204
    assert (await _sign_in(signed_in_client, OLD_PASSWORD)).status_code == 401
    assert (await _sign_in(signed_in_client, NEW_PASSWORD)).status_code == 200


async def test_change_password_keeps_every_session(signed_in_client, other_client, db):
    before = await db.scalar(select(func.count()).select_from(UserSession))

    response = await signed_in_client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": NEW_PASSWORD}
    )

    after = await db.scalar(select(func.count()).select_from(UserSession))
    assert response.status_code == 204
    assert after == before == 2
    assert (await other_client.get(ME_URL)).status_code == 200
    assert (await signed_in_client.get(ME_URL)).status_code == 200


async def test_change_password_without_cookie_is_refused(client):
    response = await client.post(
        PASSWORD_URL, json={"current_password": OLD_PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 401


async def delete_account(client, password=OLD_PASSWORD):
    return await client.request("DELETE", ME_URL, json={"current_password": password})


async def change_password(client, password=OLD_PASSWORD):
    return await client.post(
        PASSWORD_URL, json={"current_password": password, "new_password": NEW_PASSWORD}
    )


@pytest.mark.parametrize("attempt", [delete_account, change_password], ids=["delete", "change"])
async def test_current_password_checks_are_limited_per_user(signed_in_client, monkeypatch, attempt):
    monkeypatch.setattr(auth_service, "password_check_limiter", RateLimiter(2, 900))

    statuses = [(await attempt(signed_in_client, "wrong-password")).status_code for _ in range(2)]
    blocked = await attempt(signed_in_client)

    assert statuses == [403, 403]
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]


async def test_a_correct_password_clears_the_attempt_count(signed_in_client, user, monkeypatch):
    limiter = RateLimiter(2, 900)
    monkeypatch.setattr(auth_service, "password_check_limiter", limiter)

    assert (await change_password(signed_in_client, "wrong-password")).status_code == 403
    assert (await change_password(signed_in_client)).status_code == 204

    assert f"password|{user.id}" not in limiter.stamps


async def account_counts(db, user_id: int) -> dict[str, int]:
    return {
        "users": await db.scalar(select(func.count()).select_from(User).where(User.id == user_id)),
        "user_sessions": await db.scalar(
            select(func.count()).select_from(UserSession).where(UserSession.user_id == user_id)
        ),
    }


async def test_delete_account_removes_the_user_and_the_owned_room_and_tells_everyone(
    db,
    user,
    bob,
    signed_in_client,
    other_client,
    bob_client,
    upload,
    upload_dir,
    ws_connect,
):
    user_id = user.id
    chat_id = await make_room(signed_in_client, "doomed")
    assert (await bob_client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    await send_with_file(bob_client, upload, chat_id, "photo.png", PNG, "image/png")
    assert len(list(upload_dir.iterdir())) == 1
    alice_sockets = [
        await open_socket(ws_connect, signed_in_client),
        await open_socket(ws_connect, other_client),
    ]
    bob_socket = await open_socket(ws_connect, bob_client)

    response = await delete_account(signed_in_client)

    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("session=") and "Max-Age=0" in cookie
    assert await account_counts(db, user_id) == {"users": 0, "user_sessions": 0}
    counts = await row_counts(db, chat_id)
    assert counts == {
        "chats": 0,
        "rooms": 0,
        "chat_members": 0,
        "messages": 0,
        "room_bans": 0,
        "room_invitations": 0,
    }
    assert list(upload_dir.iterdir()) == []
    for socket in alice_sockets:
        assert (await socket.recv())["code"] == 4401
    assert await next_event(bob_socket) == {"type": "user.deleted", "user": {"id": user_id}}
    assert await next_event(bob_socket) == {
        "type": "membership.revoked",
        "membership": {"chat_id": chat_id, "cause": "deleted"},
    }
    assert (await other_client.get(ME_URL)).status_code == 401
    assert (await delete_account(signed_in_client)).status_code == 401
    for socket in (*alice_sockets, bob_socket):
        await socket.disconnect()


async def test_delete_account_with_a_wrong_password_changes_nothing(
    db, user, bob, signed_in_client, other_client, bob_client
):
    user_id = user.id
    chat_id = await make_room(signed_in_client, "kept")
    assert (await bob_client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    before = await row_counts(db, chat_id)

    response = await delete_account(signed_in_client, "wrong-password")

    assert response.status_code == 403
    assert response.json() == {"detail": "Current password is incorrect"}
    assert "set-cookie" not in response.headers
    assert await account_counts(db, user_id) == {"users": 1, "user_sessions": 2}
    assert await row_counts(db, chat_id) == before
    assert before["chat_members"] == 2


@pytest.mark.parametrize("body", [{}, {"current_password": "x" * 129}], ids=["missing", "too-long"])
async def test_delete_account_with_an_invalid_body_is_refused(signed_in_client, db, user, body):
    user_id = user.id

    response = await signed_in_client.request("DELETE", ME_URL, json=body)

    assert response.status_code == 422
    assert (await account_counts(db, user_id))["users"] == 1


async def test_delete_account_without_cookie_is_refused(client):
    assert (await delete_account(client)).status_code == 401


async def test_delete_account_without_an_owned_room_removes_only_the_user(
    db, user, bob, signed_in_client, bob_client
):
    user_id = user.id
    chat_id = await make_room(bob_client, "bobs")
    assert (await signed_in_client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    before = await row_counts(db, chat_id)

    response = await delete_account(signed_in_client)

    assert response.status_code == 204
    assert await account_counts(db, user_id) == {"users": 0, "user_sessions": 0}
    assert await row_counts(db, chat_id) == {**before, "chat_members": 1}


async def test_a_failing_socket_close_does_not_skip_the_room_work_or_fail_the_request(
    db, user, bob, signed_in_client, bob_client, ws_connect, monkeypatch, caplog
):
    user_id = user.id
    chat_id = await make_room(signed_in_client, "doomed")
    assert (await bob_client.post(f"{ROOMS_URL}{chat_id}/join")).status_code == 201
    bob_socket = await open_socket(ws_connect, bob_client)

    def broken(*args) -> None:
        raise RuntimeError("hub down")

    monkeypatch.setattr(hub, "close_user", broken)

    with caplog.at_level(logging.WARNING):
        response = await delete_account(signed_in_client)

    assert response.status_code == 204
    assert "Post-commit step failed" in caplog.text
    assert (await account_counts(db, user_id))["users"] == 0
    assert (await next_event(bob_socket))["type"] == "user.deleted"
    assert await next_event(bob_socket) == {
        "type": "membership.revoked",
        "membership": {"chat_id": chat_id, "cause": "deleted"},
    }
    await bob_socket.disconnect()


async def test_a_room_that_keeps_appearing_after_the_user_lock_ends_in_409_and_changes_nothing(
    db, user, signed_in_client, other_client, monkeypatch
):
    user_id = user.id
    chat_id = await make_room(signed_in_client, "doomed")
    before = await row_counts(db, chat_id)
    owned_chat_ids, lock = room_repository.owned_chat_ids, user_repository.lock
    locks: list[int] = []

    async def with_unlocked_room(*args, **kwargs):
        return [*await owned_chat_ids(*args, **kwargs), 999999]

    async def counting_lock(*args, **kwargs):
        locks.append(1)
        await lock(*args, **kwargs)

    monkeypatch.setattr(room_repository, "owned_chat_ids", with_unlocked_room)
    monkeypatch.setattr(user_repository, "lock", counting_lock)

    response = await delete_account(signed_in_client)

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Account deletion conflicted with another change. Try again."
    }
    assert len(locks) == 3
    assert await account_counts(db, user_id) == {"users": 1, "user_sessions": 2}
    assert await row_counts(db, chat_id) == before


OWNED_ROOMS_URL = "/api/v1/users/me/owned-rooms"


async def recorded_statements(db, client, url: str) -> list[str]:
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(db.bind.sync_connection, "before_cursor_execute", record)
    try:
        response = await client.get(url)
    finally:
        event.remove(db.bind.sync_connection, "before_cursor_execute", record)
    assert response.status_code == 200
    return [statement for statement in statements if statement.startswith("SELECT")]


async def test_owned_rooms_lists_each_owned_room_with_its_member_count(
    db, user, bob, carol, signed_in_client, bob_client, carol_client
):
    aroom = await make_room(signed_in_client, "aroom")
    asolo = await make_room(signed_in_client, "asolo")
    broom = await make_room(bob_client, "broom")
    assert (await bob_client.post(f"{ROOMS_URL}{aroom}/join")).status_code == 201
    assert (await signed_in_client.post(f"{ROOMS_URL}{broom}/join")).status_code == 201

    response = await signed_in_client.get(OWNED_ROOMS_URL)

    assert response.status_code == 200
    items = sorted(response.json(), key=lambda item: item["name"])
    assert items == [
        {"chat_id": aroom, "name": "aroom", "member_count": 2},
        {"chat_id": asolo, "name": "asolo", "member_count": 1},
    ]
    for item in items:
        members = await signed_in_client.get(f"/api/v1/chats/{item['chat_id']}/members")
        assert item["member_count"] == len(members.json())
    assert (await carol_client.get(OWNED_ROOMS_URL)).json() == []


async def test_owned_rooms_runs_one_member_count_statement_however_many_rooms_are_owned(
    db, user, carol, signed_in_client, carol_client
):
    for name in ("aroom", "asolo"):
        await make_room(signed_in_client, name)

    alice = await recorded_statements(db, signed_in_client, OWNED_ROOMS_URL)
    carol_statements = await recorded_statements(db, carol_client, OWNED_ROOMS_URL)

    assert len(alice) == len(carol_statements)
    assert sum("chat_members" in statement for statement in alice) == 1


async def test_owned_rooms_without_cookie_is_refused(client):
    assert (await client.get(OWNED_ROOMS_URL)).status_code == 401
