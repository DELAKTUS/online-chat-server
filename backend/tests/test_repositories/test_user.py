import pytest
from sqlalchemy.exc import IntegrityError

from app.repositories.user import user_repository


async def test_create_and_get_user(db):
    created = await user_repository.create(
        db, obj_in={"email": "bob@example.com", "username": "bob", "password_hash": "x"}
    )
    await db.commit()

    found = await user_repository.get(db, created.id)

    assert found is not None
    assert found.username == "bob"
    assert found.created_at is not None


@pytest.mark.parametrize(
    ("email", "username", "constraint"),
    [
        ("Bob@example.com", "bob", "ck_users_email_lower"),
        ("bob@example.com", "Bob", "ck_users_username_format"),
        ("bob@example.com", "ab", "ck_users_username_format"),
    ],
)
async def test_check_constraints_refuse_bad_rows(db, email, username, constraint):
    with pytest.raises(IntegrityError, match=constraint):
        await user_repository.create(
            db, obj_in={"email": email, "username": username, "password_hash": "x"}
        )
