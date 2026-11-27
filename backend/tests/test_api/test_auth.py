from sqlalchemy import select

from app.models.user import User

REGISTER_URL = "/api/v1/auth/register"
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


async def test_register_duplicate_conflicts(client):
    first = await client.post(REGISTER_URL, json=BODY)
    second = await client.post(REGISTER_URL, json={**BODY, "username": "alice2"})

    assert first.status_code == 201
    assert second.status_code == 409
