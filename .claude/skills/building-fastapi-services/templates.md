# FastAPI service templates

Shapes for `backend/app/`, taken from a slice that ran green on the pinned stack (pytest on PostgreSQL 18, ruff, mypy). Three parts were not run: the publish-after-commit snippet, the lifespan under a real server, and the Alembic commands. Adapt names; keep the shape. The examples use `Room` and `Message` only to show the shape; real columns come from the phase plan.

## Contents

- [Directory layout](#directory-layout)
- [Tool config](#tool-config)
- [main.py](#mainpy)
- [Lifespan](#lifespan)
- [Router registration](#router-registration)
- [Database session](#database-session)
- [Settings](#settings)
- [Model](#model)
- [Schema family](#schema-family)
- [BaseRepository](#baserepository)
- [Concrete repository](#concrete-repository)
- [PaginatedResponse](#paginatedresponse)
- [Keyset page](#keyset-page)
- [Service](#service)
- [Auth dependency](#auth-dependency)
- [Policy](#policy)
- [Endpoints](#endpoints)
- [Test db fixture](#test-db-fixture)
- [Query plan check](#query-plan-check)
- [Migrations](#migrations)

## Directory layout

Naming: model `Room` → `schemas/room.py`, `repositories/room.py`, `services/room.py`, `api/v1/endpoints/rooms.py`. Every package under `app/` and every directory under `tests/` has an `__init__.py`: without them mypy stops on two modules named `base`, and pytest cannot import `app` or two test files with the same name.

```
backend/
  pyproject.toml                dependencies, pytest, ruff
  migrations/versions/          alembic
  tests/                        mirrors app/ package layout
  app/
    main.py                     FastAPI app, lifespan, router mount, /health
    api/
      dependencies.py           current_user, require_site_admin
      exception_handlers.py     custom HTTP error handling, when needed
      v1/
        __init__.py             re-exports api_router
        api.py                  one include_router line per endpoint module
        endpoints/<plural>.py   routes only
    services/<singular>.py      business logic, commit, publish after commit
    services/<target>_client.py outbound client (mail, XMPP server API)
    repositories/base.py        generic CRUD, flush only
    repositories/<singular>.py  entity queries
    policy.py                   access decisions
    models/<singular>.py        one file per entity
    models/models.py            registration hub (imports every model file)
    schemas/<singular>.py       Base/Create/Update/InDB families
    schemas/pagination.py       PaginatedResponse[T]
    realtime/                   hub.py, presence.py, ws.py
    storage.py                  attachment blobs: write, stream, delete
    core/config.py              Settings + settings singleton
    core/lifespan.py            startup, hub, workers and shutdown
    db/base.py                  engine, SessionLocal, Base, get_db
```

## Tool config

`backend/pyproject.toml`. The pytest block puts every test and fixture on the session event loop the engine was created on. The ruff block lets `Depends(...)` and `Query(...)` sit in argument defaults and exempts the model hub, whose imports are unused by design (K025: in config, never inline).

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "session"
asyncio_default_test_loop_scope = "session"

[tool.ruff.lint.flake8-bugbear]
extend-immutable-calls = [
    "fastapi.Body",
    "fastapi.Cookie",
    "fastapi.Depends",
    "fastapi.File",
    "fastapi.Form",
    "fastapi.Header",
    "fastapi.Path",
    "fastapi.Query",
    "fastapi.Security",
]

[tool.ruff.lint.per-file-ignores]
"app/models/models.py" = ["F401"]
```

## main.py

Composition root only: config, lifespan, router mounts, exception-handler registration, health. No CORS middleware: nginx serves the frontend and proxies `/api` and `/ws` on one origin.

```python
from fastapi import FastAPI

from app.api.v1 import api_router
from app.core.config import settings
from app.core.lifespan import lifespan

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
```

## Lifespan

`app/core/lifespan.py`. The hub, the presence tracker and worker tasks start and stop here.

```python
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    yield
```

## Router registration

`api/v1/api.py`, one line per endpoint module; the prefix lives here only.

```python
from fastapi import APIRouter

from app.api.v1.endpoints import rooms

api_router = APIRouter()
api_router.include_router(rooms.router, prefix="/rooms", tags=["rooms"])
```

`api/v1/__init__.py`:

```python
from app.api.v1.api import api_router

__all__ = ["api_router"]
```

## Database session

`app/db/base.py`. `expire_on_commit=False` keeps loaded attributes readable after the service commits; a rollback still expires every loaded object. One `postgresql+psycopg://` URL serves the async app and sync Alembic.

```python
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

engine = create_async_engine(settings.DATABASE_URL)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as db:
        yield db
```

## Settings

`app/core/config.py`. Every field has a default that works under `docker compose up` with no `.env` file; the environment overrides it.

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=True)

    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Online Chat Server"
    DATABASE_URL: str = "postgresql+psycopg://chat:chat@db:5432/chat"
    SESSION_COOKIE_NAME: str = "session"
    SMTP_HOST: str = "mailpit"
    SMTP_PORT: int = 1025
    SMTP_TIMEOUT_SECONDS: int = 5


settings = Settings()
```

## Model

`app/models/<singular>.py`. Column conventions, then register the model in the `app/models/models.py` hub.

```python
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(500))
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    owner: Mapped[User] = relationship()
```

```python
from app.models.room import Room
```

## Schema family

`app/schemas/<singular>.py`. `Update` is its own `BaseModel` with every field optional; a field whose column is not nullable rejects an explicit `null`, or the request ends in a 500. The read schema carries the resolved object next to its id (K032).

```python
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.user import User as UserSchema


class RoomBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class RoomCreate(RoomBase):
    pass


class RoomUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def name_not_null(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("name cannot be null")
        return value


class RoomInDBBase(RoomBase):
    id: int
    owner_id: int
    created_at: datetime
    updated_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class Room(RoomInDBBase):
    owner: UserSchema
```

## BaseRepository

`app/repositories/base.py`. Methods flush and never commit; the service owns the transaction. `create` and `update` refresh, so server-side values (`id`, timestamps) are loaded before the object is returned. `update()` filters through mapper column names so non-column schema fields never raise; `exclude_unset=True` means omitted = leave alone, explicit `null` = clear. For a composite primary key, pass the key to `get` and `remove` as a tuple.

```python
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base


class BaseRepository[ModelType: Base, CreateSchemaType: BaseModel, UpdateSchemaType: BaseModel]:
    def __init__(self, model: type[ModelType]):
        self.model = model

    async def get(self, db: AsyncSession, id: Any) -> ModelType | None:
        return await db.get(self.model, id)

    async def get_multi(self, db: AsyncSession, *, skip: int = 0, limit: int = 100) -> list[ModelType]:
        stmt = select(self.model).order_by(*sa_inspect(self.model).primary_key).offset(skip).limit(limit)
        return list(await db.scalars(stmt))

    async def count(self, db: AsyncSession) -> int:
        return await db.scalar(select(func.count()).select_from(self.model)) or 0

    async def create(self, db: AsyncSession, *, obj_in: CreateSchemaType | dict[str, Any]) -> ModelType:
        obj_in_data = obj_in if isinstance(obj_in, dict) else obj_in.model_dump()
        db_obj = self.model(**obj_in_data)
        db.add(db_obj)
        await db.flush()
        await db.refresh(db_obj)
        return db_obj

    async def update(
        self,
        db: AsyncSession,
        *,
        db_obj: ModelType,
        obj_in: UpdateSchemaType | dict[str, Any],
    ) -> ModelType:
        update_data = obj_in if isinstance(obj_in, dict) else obj_in.model_dump(exclude_unset=True)
        column_names = {col.key for col in sa_inspect(type(db_obj)).columns}
        for field, value in update_data.items():
            if field in column_names:
                setattr(db_obj, field, value)
        await db.flush()
        await db.refresh(db_obj)
        return db_obj

    async def remove(self, db: AsyncSession, *, id: Any) -> ModelType | None:
        obj = await db.get(self.model, id)
        if obj is not None:
            await db.delete(obj)
            await db.flush()
        return obj
```

## Concrete repository

Bind the type params; add only entity-specific queries, keyword-only after `db`. A query whose result feeds a `response_model` with a nested object eager-loads it. Instantiate a module-level singleton at the bottom of the file.

```python
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.room import Room
from app.repositories.base import BaseRepository
from app.schemas.room import RoomCreate, RoomUpdate


class RoomRepository(BaseRepository[Room, RoomCreate, RoomUpdate]):
    def __init__(self) -> None:
        super().__init__(Room)

    async def get_with_owner(self, db: AsyncSession, *, room_id: int) -> Room | None:
        stmt = select(Room).where(Room.id == room_id).options(selectinload(Room.owner))
        return await db.scalar(stmt)

    async def get_by_owner(
        self, db: AsyncSession, *, owner_id: int, skip: int = 0, limit: int = 100
    ) -> list[Room]:
        stmt = (
            select(Room)
            .where(Room.owner_id == owner_id)
            .options(selectinload(Room.owner))
            .order_by(Room.id)
            .offset(skip)
            .limit(limit)
        )
        return list(await db.scalars(stmt))

    async def count_by_owner(self, db: AsyncSession, *, owner_id: int) -> int:
        stmt = select(func.count()).select_from(Room).where(Room.owner_id == owner_id)
        return await db.scalar(stmt) or 0


room_repository = RoomRepository()
```

## PaginatedResponse

`app/schemas/pagination.py`. For offset lists only.

```python
from pydantic import BaseModel


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int
```

## Keyset page

Message history only. The repository fetches one row more than `limit`; the service turns that into `has_more`. Needs a unique index on `(chat_id, seq)`.

```python
async def get_page(
    self, db: AsyncSession, *, chat_id: int, before_seq: int | None = None, limit: int = 50
) -> list[Message]:
    stmt = select(Message).where(Message.chat_id == chat_id)
    if before_seq is not None:
        stmt = stmt.where(Message.seq < before_seq)
    return list(await db.scalars(stmt.order_by(Message.seq.desc()).limit(limit + 1)))
```

```python
class MessagePage(BaseModel):
    items: list[Message]
    has_more: bool
```

```python
rows = await message_repository.get_page(db, chat_id=chat_id, before_seq=before_seq, limit=limit)
return MessagePage(items=[MessageSchema.model_validate(row) for row in rows[:limit]], has_more=len(rows) > limit)
```

## Service

Repository returns `None`; the service raises 404. The service asks the policy, commits once after its last write, and maps a unique violation to 409 on create and on update alike. Instantiate a module-level singleton at the bottom of the file.

```python
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import policy
from app.models.room import Room
from app.models.user import User
from app.repositories.room import room_repository
from app.repositories.room_member import room_member_repository
from app.schemas.room import RoomCreate, RoomUpdate


class RoomService:
    def __init__(self) -> None:
        self.repository = room_repository

    async def get_room(self, db: AsyncSession, *, room_id: int, user: User) -> Room:
        room = await self.repository.get_with_owner(db, room_id=room_id)
        if not room:
            raise HTTPException(status_code=404, detail="Room not found")
        if not await policy.can_read_room(db, user_id=user.id, room_id=room.id):
            raise HTTPException(status_code=403, detail="Not a member of this room")
        return room

    async def create_room(self, db: AsyncSession, *, obj_in: RoomCreate, user: User) -> Room:
        try:
            room = await self.repository.create(db, obj_in={**obj_in.model_dump(), "owner_id": user.id})
            await room_member_repository.create(db, obj_in={"room_id": room.id, "user_id": user.id})
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(status_code=409, detail="Room name already taken") from exc
        return await self.get_room(db, room_id=room.id, user=user)

    async def update_room(self, db: AsyncSession, *, room_id: int, obj_in: RoomUpdate, user: User) -> Room:
        room = await self.get_room(db, room_id=room_id, user=user)
        try:
            room = await self.repository.update(db, db_obj=room, obj_in=obj_in)
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(status_code=409, detail="Room name already taken") from exc
        return room

    async def list_by_owner(
        self, db: AsyncSession, *, owner_id: int, skip: int, limit: int
    ) -> tuple[list[Room], int]:
        items = await self.repository.get_by_owner(db, owner_id=owner_id, skip=skip, limit=limit)
        total = await self.repository.count_by_owner(db, owner_id=owner_id)
        return items, total


room_service = RoomService()
```

A write other users must see live publishes only after the commit succeeds:

```python
message = await message_repository.create(db, obj_in=data)
await db.commit()
hub.publish(f"chat:{chat_id}", {"type": "message.created", "message": MessageSchema.model_validate(message).model_dump(mode="json")})
```

## Auth dependency

`app/api/dependencies.py`. Returns the signed-in user or raises 401.

```python
from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.base import get_db
from app.models.user import User
from app.services.session import session_service


async def current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    user = await session_service.resolve_user(db, token=token) if token else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user
```

## Policy

`app/policy.py`. One function per decision; it reads through repositories and returns `bool`. The caller turns `False` into 403.

```python
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.room_member import room_member_repository


async def can_read_room(db: AsyncSession, *, user_id: int, room_id: int) -> bool:
    return await room_member_repository.exists(db, room_id=room_id, user_id=user_id)
```

## Endpoints

Single object, create (201), update, and an offset list. A cross-field input check (for example a date range given backwards) raises 422 here, before the service call; every filter the endpoint accepts goes to the service and applies to both the fetch and the count.

```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import current_user
from app.db.base import get_db
from app.models.user import User
from app.schemas.pagination import PaginatedResponse
from app.schemas.room import Room as RoomSchema
from app.schemas.room import RoomCreate, RoomUpdate
from app.services.room import room_service

router = APIRouter()


@router.get("/{room_id}", response_model=RoomSchema)
async def get_room(
    room_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_service.get_room(db, room_id=room_id, user=user)


@router.post("/", response_model=RoomSchema, status_code=201)
async def create_room(
    obj_in: RoomCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_service.create_room(db, obj_in=obj_in, user=user)


@router.patch("/{room_id}", response_model=RoomSchema)
async def update_room(
    room_id: int,
    obj_in: RoomUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    return await room_service.update_room(db, room_id=room_id, obj_in=obj_in, user=user)


@router.get("/", response_model=PaginatedResponse[RoomSchema])
async def list_my_rooms(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    items, total = await room_service.list_by_owner(db, owner_id=user.id, skip=skip, limit=limit)
    pages = (total + limit - 1) // limit if total else 1
    return PaginatedResponse(
        items=items, total=total, page=skip // limit + 1, size=len(items), pages=pages
    )
```

## Test db fixture

`tests/conftest.py`. `join_transaction_mode="create_savepoint"` turns service commits into savepoints; overriding `get_db` puts the HTTP client on the same transaction, and the outer rollback undoes the whole test. The database is a throwaway container, never the compose database.

```python
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.community.postgres import PostgresContainer

import app.models.models
from app.db.base import Base, get_db
from app.main import app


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
async def db(db_engine):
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

        app.dependency_overrides[get_db] = override_get_db
        try:
            yield session
        finally:
            app.dependency_overrides.pop(get_db, None)
            await session.close()
            await transaction.rollback()


@pytest_asyncio.fixture(loop_scope="session")
async def client(db):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
```

Entity fixtures commit. A service rollback (the 409 path) discards rows that were only flushed, so a later request in the same test would not find them.

```python
from app.repositories.room import room_repository
from app.repositories.room_member import room_member_repository
from app.repositories.user import user_repository


@pytest_asyncio.fixture(loop_scope="session")
async def user(db):
    user = await user_repository.create(db, obj_in={"username": "alice"})
    await db.commit()
    return user


@pytest_asyncio.fixture(loop_scope="session")
async def room(db, user):
    room = await room_repository.create(db, obj_in={"name": "general", "owner_id": user.id})
    await room_member_repository.create(db, obj_in={"room_id": room.id, "user_id": user.id})
    await db.commit()
    return room
```

- After a request that rolls back, every ORM object the test still holds is expired, and reading it raises `MissingGreenlet`. Read what the test needs into a local first: `room_id = room.id`.
- `now()` is the transaction start time, and a test is one transaction, so `created_at == updated_at` there. Assert `updated_at is not None`, not an order.

## Query plan check

Verification only, never app code. Run it in the backend container against the compose database after loading the demo data.

```python
sql = str(stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
print("\n".join((await db.execute(text("EXPLAIN (ANALYZE, BUFFERS) " + sql))).scalars()))
```

## Migrations

Run in `backend/`. The container entrypoint runs `alembic upgrade head` before the server starts.

```bash
alembic revision --autogenerate -m "describe what changed"
# review migrations/versions/<new file> before applying
alembic upgrade head

alembic current       # applied version
alembic history       # all migrations
alembic downgrade -1  # roll back one
```
