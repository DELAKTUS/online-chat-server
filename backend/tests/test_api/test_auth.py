from sqlalchemy import func, select

from app.models.user import User

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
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


LOGIN_BODY = {"email": BODY["email"], "password": BODY["password"]}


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
