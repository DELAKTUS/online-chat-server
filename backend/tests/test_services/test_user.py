import pytest
from fastapi import HTTPException

from app.services.user import user_service


async def test_get_by_username_returns_the_user(db, bob):
    found = await user_service.get_by_username(db, username="bob")

    assert found.id == bob.id


async def test_get_by_username_names_the_missing_user_in_a_404(db):
    with pytest.raises(HTTPException) as exc:
        await user_service.get_by_username(db, username="nobody")

    assert exc.value.status_code == 404
    assert exc.value.detail == 'No user named "nobody"'
