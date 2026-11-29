import logging

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.loadtest_accounts import create_accounts
from app.models.user import User
from app.repositories.user import user_repository
from tests.test_api.test_users import delete_account

NAMES = ["loadtest-a-001", "loadtest-a-002", "loadtest-a-003"]


@pytest.fixture(autouse=True)
def three_clients(monkeypatch):
    monkeypatch.setattr(settings, "LOADTEST_CLIENTS", 3)


async def user_count(db) -> int:
    return await db.scalar(select(func.count()).select_from(User))


async def test_three_accounts_are_created_and_one_signs_in_with_the_load_test_password(
    db, client, caplog
):
    caplog.set_level(logging.INFO)

    await create_accounts(db)

    users = (await db.execute(select(User.username, User.email).order_by(User.id))).all()
    assert [tuple(row) for row in users] == [(name, f"{name}@chat.test") for name in NAMES]
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "loadtest-a-002@chat.test", "password": settings.LOADTEST_PASSWORD},
    )
    assert response.status_code == 200
    assert "Load-test accounts ready: 3 on a.chat.test (created 3)" in caplog.messages


async def test_a_second_run_creates_none_and_succeeds(db, caplog):
    await create_accounts(db)
    caplog.set_level(logging.INFO)
    caplog.clear()

    await create_accounts(db)

    assert await user_count(db) == 3
    assert "Load-test accounts ready: 3 on a.chat.test (created 0)" in caplog.messages


async def assert_refused(db, caplog, message: str) -> None:
    with pytest.raises(SystemExit) as refusal:
        await create_accounts(db)

    assert refusal.value.code == 1
    assert message in caplog.messages


async def test_a_retired_username_stops_the_run_and_is_named(db, signed_in_user, caplog):
    _, http = await signed_in_user("loadtest-a-002")
    assert (await delete_account(http, "correct-horse-battery")).status_code == 204

    await assert_refused(
        db, caplog, "Load-test account conflict: loadtest-a-002: Username already taken"
    )

    assert await user_repository.get_by_username(db, username="loadtest-a-003") is None


async def test_an_email_held_by_another_user_stops_the_run_and_is_named(db, caplog):
    await user_repository.create(
        db, obj_in={"email": "loadtest-a-001@chat.test", "username": "zed", "password_hash": "x"}
    )
    await db.commit()

    await assert_refused(
        db, caplog, "Load-test account conflict: loadtest-a-001: Email already registered"
    )
