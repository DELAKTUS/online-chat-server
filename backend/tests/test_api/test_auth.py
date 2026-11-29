from datetime import timedelta

from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.core import security
from app.core.rate_limit import RateLimiter
from app.core.security import password_hash, token_digest
from app.main import app
from app.models.user import User
from app.models.user_session import UserSession
from app.realtime.hub import hub
from app.repositories.user import user_repository
from app.repositories.user_session import user_session_repository
from app.services.auth import auth_service

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/users/me"
BODY = {"email": "alice@example.com", "username": "alice", "password": "correct-horse-battery"}


async def test_register_creates_user(client):
    response = await client.post(REGISTER_URL, json=BODY)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == BODY["email"]
    assert body["username"] == BODY["username"]
    assert isinstance(body["id"], int)
    assert body["created_at"]
    assert not any("password" in key for key in body)


async def test_register_stores_argon2_hash(client, db):
    await client.post(REGISTER_URL, json=BODY)

    stored = await db.scalar(select(User.password_hash).where(User.username == BODY["username"]))

    assert stored is not None
    assert stored.startswith("$argon2id$")
    assert stored != BODY["password"]


async def test_register_duplicate_email_in_other_case_conflicts(client):
    first = await client.post(REGISTER_URL, json=BODY)
    second = await client.post(
        REGISTER_URL, json={**BODY, "email": "Alice@Example.COM", "username": "alice2"}
    )

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"] == "Email already registered"


async def test_register_duplicate_username_in_other_case_conflicts(client):
    await client.post(REGISTER_URL, json=BODY)

    response = await client.post(
        REGISTER_URL, json={**BODY, "email": "other@example.com", "username": "ALICE"}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Username already taken"


async def test_register_same_payload_twice_stores_one_row(client, db):
    first = await client.post(REGISTER_URL, json=BODY)
    second = await client.post(REGISTER_URL, json=BODY)

    count = await db.scalar(
        select(func.count()).select_from(User).where(User.email == BODY["email"])
    )

    assert (first.status_code, second.status_code) == (201, 409)
    assert count == 1


async def test_register_accepts_special_use_email_domain(client):
    response = await client.post(REGISTER_URL, json={**BODY, "email": "me@chat.local"})

    assert response.status_code == 201
    assert response.json()["email"] == "me@chat.local"


async def test_register_reserved_username_is_refused(client):
    response = await client.post(REGISTER_URL, json={**BODY, "username": "Admin"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "This username is reserved"


async def _delete_own_account(client, body):
    await client.post(REGISTER_URL, json=body)
    await client.post(LOGIN_URL, json={"email": body["email"], "password": body["password"]})
    response = await client.request("DELETE", ME_URL, json={"current_password": body["password"]})
    assert response.status_code == 204


async def test_register_refuses_a_deleted_username_every_time(client):
    await _delete_own_account(client, BODY)
    again = {**BODY, "email": "new@example.com"}

    statuses = [(await client.post(REGISTER_URL, json=again)) for _ in range(2)]

    assert [r.status_code for r in statuses] == [409, 409]
    assert statuses[0].json() == {"detail": "Username already taken"}


async def test_register_refuses_a_deleted_username_in_other_case(client):
    await _delete_own_account(client, BODY)

    response = await client.post(
        REGISTER_URL, json={**BODY, "email": "new@example.com", "username": "ALICE"}
    )

    assert response.status_code == 409


async def test_register_accepts_the_email_of_a_deleted_account(client):
    await _delete_own_account(client, BODY)

    response = await client.post(REGISTER_URL, json={**BODY, "username": "alice-two"})

    assert response.status_code == 201


async def test_create_user_flushes_without_committing_and_accepts_a_reserved_name(db, monkeypatch):
    commits: list[str] = []
    commit = db.commit

    async def spy_commit() -> None:
        commits.append("commit")
        await commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    created = await auth_service.create_user(
        db, email="admin@example.com", username="admin", password="admin-pass-1"
    )

    assert created.id is not None
    assert (created.username, commits) == ("admin", [])


CHROME_MAC = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)
LOGIN_BODY = {"email": BODY["email"], "password": BODY["password"]}


async def test_register_is_limited_per_client_ip(client, monkeypatch):
    monkeypatch.setattr(auth_service, "anonymous_limiter", RateLimiter(2, 900))
    bodies = [{**BODY, "email": f"u{n}@example.com", "username": f"user{n}"} for n in range(3)]

    statuses = [(await client.post(REGISTER_URL, json=body)).status_code for body in bodies]

    assert statuses == [201, 201, 429]


async def test_login_is_limited_per_client_ip_across_emails(client, user, monkeypatch):
    monkeypatch.setattr(auth_service, "login_ip_limiter", RateLimiter(2, 900))
    bodies = [{**LOGIN_BODY, "email": f"nobody{n}@example.com"} for n in range(3)]

    statuses = [(await client.post(LOGIN_URL, json=body)).status_code for body in bodies]

    assert statuses == [401, 401, 429]


async def test_login_refused_for_a_busy_queue_does_not_count_as_a_failed_password(
    client, user, monkeypatch
):
    monkeypatch.setattr(auth_service, "login_limiter", RateLimiter(2, 900))
    with monkeypatch.context() as busy_queue:
        busy_queue.setattr(security.settings, "PASSWORD_HASH_QUEUE_LIMIT", 0)
        busy = [(await client.post(LOGIN_URL, json=LOGIN_BODY)).status_code for _ in range(3)]
    retry = await client.post(LOGIN_URL, json=LOGIN_BODY)

    assert busy == [503, 503, 503]
    assert retry.status_code == 200


async def test_login_keep_signed_in_sets_persistent_http_only_cookie(client, user):
    response = await client.post(LOGIN_URL, json={**LOGIN_BODY, "keep_signed_in": True})

    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert response.json()["username"] == "alice"
    assert cookie.startswith("session=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Max-Age=2592000" in cookie


async def test_login_without_keep_signed_in_defaults_to_persistent_cookie(client, user):
    response = await client.post(LOGIN_URL, json=LOGIN_BODY)

    assert response.status_code == 200
    assert "Max-Age=2592000" in response.headers["set-cookie"]


async def test_login_without_keep_signed_in_sets_session_cookie(client, user):
    response = await client.post(LOGIN_URL, json={**LOGIN_BODY, "keep_signed_in": False})

    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "max-age" not in cookie
    assert "expires" not in cookie


async def test_login_email_is_case_insensitive(client, user):
    response = await client.post(LOGIN_URL, json={**LOGIN_BODY, "email": "ALICE@EXAMPLE.COM"})

    assert response.status_code == 200
    assert response.json()["username"] == "alice"


async def test_login_wrong_password_and_unknown_email_look_the_same(client, user):
    wrong_password = await client.post(LOGIN_URL, json={**LOGIN_BODY, "password": "wrong-password"})
    unknown_email = await client.post(LOGIN_URL, json={**LOGIN_BODY, "email": "nobody@example.com"})

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json() == {"detail": "Invalid email or password"}


async def _only_session(db, user):
    return await db.scalar(select(UserSession).where(UserSession.user_id == user.id))


async def test_login_row_expires_30_days_after_creation_when_kept(client, db, user):
    await client.post(LOGIN_URL, json={**LOGIN_BODY, "keep_signed_in": True})

    row = await _only_session(db, user)

    assert row.expires_at - row.created_at == timedelta(days=30)


async def test_login_row_expires_24_hours_after_creation_when_not_kept(client, db, user):
    await client.post(LOGIN_URL, json={**LOGIN_BODY, "keep_signed_in": False})

    row = await _only_session(db, user)

    assert row.expires_at - row.created_at == timedelta(hours=24)


async def test_login_row_stores_digest_label_and_ip_not_the_token(client, db, user):
    response = await client.post(LOGIN_URL, json=LOGIN_BODY, headers={"User-Agent": CHROME_MAC})

    row = await _only_session(db, user)
    token = response.cookies["session"]

    assert row.token_hash == token_digest(token)
    assert row.token_hash != token
    assert row.client_label == "Chrome 130 on Mac OS X"
    assert row.ip == "127.0.0.1"


async def test_login_without_user_agent_labels_unknown_browser(client, db, user):
    await client.post(LOGIN_URL, json=LOGIN_BODY, headers={"User-Agent": ""})

    row = await _only_session(db, user)

    assert row.client_label == "Unknown browser"


async def test_login_purges_only_the_users_own_expired_sessions(client, db, user):
    bob = await user_repository.create(
        db, obj_in={"email": "bob@example.com", "username": "bob", "password_hash": "x"}
    )
    for owner, marker in ((user, "a"), (bob, "b")):
        await user_session_repository.create(
            db,
            obj_in={
                "user_id": owner.id,
                "token_hash": marker * 64,
                "client_label": "Old browser",
                "ip": None,
                "expires_at": func.now() - timedelta(seconds=1),
            },
        )
    await db.commit()

    assert (await client.post(LOGIN_URL, json=LOGIN_BODY)).status_code == 200

    remaining = set(await db.scalars(select(UserSession.token_hash)))
    assert "a" * 64 not in remaining
    assert "b" * 64 in remaining


async def test_failed_login_creates_no_session(client, db, user):
    await client.post(LOGIN_URL, json={**LOGIN_BODY, "password": "wrong-password"})

    count = await db.scalar(select(func.count()).select_from(UserSession))

    assert count == 0


WRONG_BODY = {**LOGIN_BODY, "password": "wrong-password"}


async def test_login_is_refused_after_five_failures_even_with_the_right_password(client, user):
    statuses = [(await client.post(LOGIN_URL, json=WRONG_BODY)).status_code for _ in range(5)]

    blocked = await client.post(LOGIN_URL, json=LOGIN_BODY)

    assert statuses == [401] * 5
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
    assert blocked.json()["detail"].startswith("Too many sign-in attempts.")


async def test_successful_login_clears_the_failure_count(client, user):
    for _ in range(4):
        await client.post(LOGIN_URL, json=WRONG_BODY)
    assert (await client.post(LOGIN_URL, json=LOGIN_BODY)).status_code == 200

    statuses = [(await client.post(LOGIN_URL, json=WRONG_BODY)).status_code for _ in range(5)]

    assert statuses == [401] * 5


async def test_block_is_per_client_ip_and_email(client, db, user):
    await user_repository.create(
        db,
        obj_in={
            "email": "bob@example.com",
            "username": "bob",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    for _ in range(5):
        await client.post(LOGIN_URL, json=WRONG_BODY)

    async with AsyncClient(
        transport=ASGITransport(app=app, client=("10.0.0.9", 50000)), base_url="http://test"
    ) as elsewhere:
        other_ip = await elsewhere.post(LOGIN_URL, json=LOGIN_BODY)
    other_email = await client.post(LOGIN_URL, json={**LOGIN_BODY, "email": "bob@example.com"})

    assert other_ip.status_code == 200
    assert other_email.status_code == 200


async def test_logout_ends_only_the_current_session(signed_in_client, db, user):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as other:
        await other.post(LOGIN_URL, json=LOGIN_BODY)

        response = await signed_in_client.post(LOGOUT_URL)

        remaining = await db.scalar(select(func.count()).select_from(UserSession))
        assert response.status_code == 204
        assert "Max-Age=0" in response.headers["set-cookie"]
        assert remaining == 1
        assert (await signed_in_client.get(ME_URL)).status_code == 401
        assert (await other.get(ME_URL)).status_code == 200


async def test_logout_closes_only_the_signing_out_sessions_sockets(
    signed_in_client, other_client, ws_connect, user
):
    mine = await ws_connect(signed_in_client.cookies["session"])
    assert (await mine.recv())["type"] == "websocket.accept"
    theirs = await ws_connect(other_client.cookies["session"])
    assert (await theirs.recv())["type"] == "websocket.accept"

    response = await signed_in_client.post(LOGOUT_URL)

    assert response.status_code == 204
    closed = await mine.recv()
    assert (closed["type"], closed["code"]) == ("websocket.close", 4401)
    assert sorted(c.closing for c in hub.topics[f"user:{user.id}"]) == [False, True]
    await mine.disconnect()
    await theirs.disconnect()


async def test_logout_without_cookie_is_refused(client):
    response = await client.post(LOGOUT_URL)

    assert response.status_code == 401
