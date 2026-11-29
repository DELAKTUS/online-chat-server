import asyncio
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import token_digest
from app.models.user import User
from app.repositories.password_reset import password_reset_repository
from app.repositories.user import user_repository


async def test_concurrent_consume_lets_exactly_one_through(db_engine):
    digest = token_digest("race-token")
    async with AsyncSession(db_engine, expire_on_commit=False) as setup:
        owner = await user_repository.create(
            setup,
            obj_in={
                "email": "race@example.com",
                "username": f"racer-{uuid4().hex[:8]}",
                "password_hash": "x",
            },
        )
        await password_reset_repository.create(
            setup,
            obj_in={
                "user_id": owner.id,
                "token_hash": digest,
                "expires_at": func.now() + timedelta(hours=1),
            },
        )
        await setup.commit()
    first, second = AsyncSession(db_engine), AsyncSession(db_engine)
    try:
        first_result = await password_reset_repository.consume(first, token_hash=digest)
        waiting = asyncio.create_task(password_reset_repository.consume(second, token_hash=digest))
        await asyncio.sleep(0.2)
        assert not waiting.done()
        await first.commit()

        assert first_result == owner.id
        assert await waiting is None
    finally:
        await first.close()
        await second.close()
        async with AsyncSession(db_engine) as cleanup:
            await cleanup.execute(delete(User).where(User.id == owner.id))
            await cleanup.commit()
