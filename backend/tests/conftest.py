import asyncio
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.community.postgres import PostgresContainer

import app.models.models
import app.realtime.ws as ws_module
import app.services.auth as auth_module
from app.core.config import settings
from app.core.rate_limit import RateLimiter
from app.core.security import password_hash
from app.db.base import Base, get_db
from app.main import app
from app.realtime.hub import hub
from app.realtime.presence import presence
from app.repositories.chat import chat_repository
from app.repositories.message import message_repository
from app.repositories.user import user_repository
from app.services.auth import auth_service
from app.services.xmpp_client import xmpp_client


@pytest.fixture(autouse=True)
def fresh_login_limiter(monkeypatch):
    monkeypatch.setattr(
        auth_service,
        "login_ip_limiter",
        RateLimiter(settings.LOGIN_IP_LIMIT, settings.ANONYMOUS_WRITE_WINDOW_SECONDS),
    )
    monkeypatch.setattr(
        auth_service,
        "login_limiter",
        RateLimiter(settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS),
    )
    monkeypatch.setattr(
        auth_service,
        "xmpp_limiter",
        RateLimiter(settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS),
    )
    monkeypatch.setattr(
        auth_service,
        "password_check_limiter",
        RateLimiter(settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS),
    )
    monkeypatch.setattr(
        auth_service,
        "reset_limiter",
        RateLimiter(settings.RESET_REQUEST_LIMIT, settings.RESET_REQUEST_WINDOW_SECONDS),
    )
    monkeypatch.setattr(
        auth_service,
        "anonymous_limiter",
        RateLimiter(settings.ANONYMOUS_WRITE_LIMIT, settings.ANONYMOUS_WRITE_WINDOW_SECONDS),
    )


@pytest.fixture(autouse=True)
def xmpp_calls(monkeypatch):
    mock = AsyncMock(return_value=0)
    monkeypatch.setattr(xmpp_client, "call", mock)
    return mock


@pytest.fixture(autouse=True)
def upload_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def upload():
    async def post(
        client: httpx.AsyncClient,
        chat_id: int,
        name: str = "notes.txt",
        data: bytes = b"hello",
        content_type: str = "text/plain",
    ) -> httpx.Response:
        return await client.post(
            "/api/v1/attachments",
            data={"chat_id": str(chat_id)},
            files={"file": (name, data, content_type)},
        )

    return post


@pytest.fixture(autouse=True)
def fresh_hub():
    yield
    hub.topics.clear()
    hub.sessions.clear()
    hub.user_locks.clear()
    hub.closers.clear()
    hub.typing_relayed.clear()
    for handle in presence.pending_offline.values():
        handle.cancel()
    presence.tabs.clear()
    presence.published.clear()
    presence.last_topics.clear()
    presence.pending_offline.clear()
    presence.hidden.clear()


@pytest.fixture(scope="session")
def database_url():
    with PostgresContainer("postgres:18-alpine", driver="psycopg") as postgres:
        yield postgres.get_connection_url()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def db_engine(database_url):
    engine = create_async_engine(database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(loop_scope="session")
async def db(db_engine, monkeypatch):
    async with db_engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            autoflush=False,
            join_transaction_mode="create_savepoint",
        )

        async def override_get_db():
            yield session

        @asynccontextmanager
        async def reuse_session():
            yield session

        monkeypatch.setattr(auth_module, "SessionLocal", reuse_session)
        monkeypatch.setattr(ws_module, "SessionLocal", reuse_session)
        app.dependency_overrides[get_db] = override_get_db
        try:
            yield session
        finally:
            app.dependency_overrides.pop(get_db, None)
            await session.close()
            await transaction.rollback()


@pytest_asyncio.fixture(loop_scope="session")
async def user(db):
    created = await user_repository.create(
        db,
        obj_in={
            "email": "alice@example.com",
            "username": "alice",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    return created


@pytest_asyncio.fixture(loop_scope="session")
async def add_message(db):
    async def add(chat_id: int, author_id: int | None, text: str = "m") -> int:
        seq = await chat_repository.next_seq(db, chat_id=chat_id)
        await message_repository.create(
            db, obj_in={"chat_id": chat_id, "seq": seq, "author_id": author_id, "text": text}
        )
        await db.commit()
        return seq

    return add


@pytest_asyncio.fixture(loop_scope="session")
async def client(db):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http


@pytest_asyncio.fixture(loop_scope="session")
async def other_client(db, user):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": "correct-horse-battery"},
        )
        assert response.status_code == 200
        yield http


@pytest_asyncio.fixture(loop_scope="session")
async def signed_in_client(client, user):
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "correct-horse-battery", "keep_signed_in": True},
    )
    assert response.status_code == 200
    return client


@pytest_asyncio.fixture(loop_scope="session")
async def bob(db):
    created = await user_repository.create(
        db,
        obj_in={
            "email": "bob@example.com",
            "username": "bob",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    return created


@pytest_asyncio.fixture(loop_scope="session")
async def bob_client(db, bob):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post(
            "/api/v1/auth/login",
            json={"email": bob.email, "password": "correct-horse-battery"},
        )
        assert response.status_code == 200
        yield http


@pytest_asyncio.fixture(loop_scope="session")
async def carol(db):
    created = await user_repository.create(
        db,
        obj_in={
            "email": "carol@example.com",
            "username": "carol",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    return created


@pytest_asyncio.fixture(loop_scope="session")
async def carol_client(db, carol):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post(
            "/api/v1/auth/login",
            json={"email": carol.email, "password": "correct-horse-battery"},
        )
        assert response.status_code == 200
        yield http


@pytest_asyncio.fixture(loop_scope="session")
async def dave(db):
    created = await user_repository.create(
        db,
        obj_in={
            "email": "dave@example.com",
            "username": "dave",
            "password_hash": password_hash.hash("correct-horse-battery"),
        },
    )
    await db.commit()
    return created


@pytest_asyncio.fixture(loop_scope="session")
async def dave_client(db, dave):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post(
            "/api/v1/auth/login",
            json={"email": dave.email, "password": "correct-horse-battery"},
        )
        assert response.status_code == 200
        yield http


@pytest_asyncio.fixture(loop_scope="session")
async def signed_in_user(db):
    clients: list[AsyncClient] = []

    async def create(username: str):
        created = await user_repository.create(
            db,
            obj_in={
                "email": f"{username}@example.com",
                "username": username,
                "password_hash": password_hash.hash("correct-horse-battery"),
            },
        )
        await db.commit()
        http = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(http)
        response = await http.post(
            "/api/v1/auth/login", json={"email": created.email, "password": "correct-horse-battery"}
        )
        assert response.status_code == 200
        return created, http

    yield create
    for http in clients:
        await http.aclose()


class AsgiSocket:
    def __init__(self, path: str, headers: dict[str, str]) -> None:
        self.inbox: asyncio.Queue[dict] = asyncio.Queue()
        self.outbox: asyncio.Queue[dict] = asyncio.Queue()
        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0"},
            "scheme": "ws",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "client": ("127.0.0.1", 1),
            "server": ("test", 80),
            "subprotocols": [],
            "state": {},
        }
        self.task = asyncio.create_task(app(scope, self.inbox.get, self.outbox.put))
        self.inbox.put_nowait({"type": "websocket.connect"})

    async def recv(self) -> dict:
        return await asyncio.wait_for(self.outbox.get(), 2)

    async def send_text(self, text: str) -> None:
        await self.inbox.put({"type": "websocket.receive", "text": text})

    async def disconnect(self, code: int = 1000) -> None:
        await self.inbox.put({"type": "websocket.disconnect", "code": code})
        await asyncio.wait_for(self.task, 2)


@pytest.fixture
def ws_connect():
    async def connect(
        cookie: str | None, origin: str | None = "http://test", host: str = "test"
    ) -> AsgiSocket:
        headers = {"host": host}
        if origin is not None:
            headers["origin"] = origin
        if cookie is not None:
            headers["cookie"] = f"session={cookie}"
        return AsgiSocket("/ws", headers)

    return connect
