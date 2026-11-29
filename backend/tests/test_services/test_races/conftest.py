import asyncio

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.repositories.user import user_repository


@pytest_asyncio.fixture(loop_scope="session")
async def race_engine(db_engine):
    yield db_engine
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with db_engine.begin() as connection:
        await connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        await connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def wait_for_lock(race_engine):
    async def wait(pid: int, timeout: float = 3.0) -> bool:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        async with race_engine.connect() as connection:
            while loop.time() < deadline:
                waiting = await connection.scalar(
                    text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"),
                    {"pid": pid},
                )
                await connection.commit()
                if waiting == "Lock":
                    return True
                await asyncio.sleep(0.02)
        return False

    return wait


@pytest.fixture
def hold_commit():
    def hold(session: AsyncSession) -> tuple[asyncio.Event, asyncio.Event]:
        reached, gate = asyncio.Event(), asyncio.Event()
        commit = session.commit

        async def held_commit() -> None:
            reached.set()
            await gate.wait()
            await commit()

        session.commit = held_commit
        return reached, gate

    return hold


@pytest.fixture
def make_user(race_engine):
    async def make(name: str) -> int:
        async with AsyncSession(race_engine, expire_on_commit=False, autoflush=False) as session:
            created = await user_repository.create(
                session,
                obj_in={"email": f"{name}@example.com", "username": name, "password_hash": "x"},
            )
            await session.commit()
            return created.id

    return make
