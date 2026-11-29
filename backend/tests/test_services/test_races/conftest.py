import asyncio
from collections.abc import Awaitable, Callable

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.models.user import User
from app.repositories.user import user_repository

type Actor = tuple[int, Callable[[AsyncSession, User], Awaitable[object]]]


def new_session(engine) -> AsyncSession:
    return AsyncSession(engine, expire_on_commit=False, autoflush=False)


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


@pytest.fixture
def race(race_engine, wait_for_lock, hold_commit):
    async def run(held: Actor, waiting: Actor) -> tuple[object, object]:
        async with new_session(race_engine) as session_a, new_session(race_engine) as session_b:
            reached, gate = hold_commit(session_a)
            pid = await session_b.scalar(text("SELECT pg_backend_pid()"))
            tasks: list[asyncio.Task] = []
            try:
                for session, (user_id, call) in ((session_a, held), (session_b, waiting)):

                    async def go(session=session, user_id=user_id, call=call) -> object:
                        return await call(session, await session.get(User, user_id))

                    tasks.append(asyncio.create_task(go()))
                    if session is session_a:
                        await asyncio.wait_for(reached.wait(), 5)
                assert await wait_for_lock(pid)
            finally:
                gate.set()
                results = await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), 5)
        return results[0], results[1]

    return run
