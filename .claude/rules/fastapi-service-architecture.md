---
paths:
  - "backend/**/*.py"
---

# FastAPI Service Rules

The backend is one FastAPI service in `backend/`, run by a single uvicorn worker. To add an endpoint, entity, migration, policy check, outbound client, or tests, use the `building-fastapi-services` skill — it holds the templates. The realtime, presence and attachment design is in `.planning/research/ARCHITECTURE.md`; where the folder layout or the code samples there differ from this file, this file wins.

## Layers

`endpoint → service → repository → model → DB`

| Layer | Owns | Forbidden |
|-------|------|-----------|
| `app/api/v1/endpoints/<plural>.py` | Route, query/path validation, `current_user` dependency, response assembly | Business logic, any DB query, `commit` |
| `app/services/<singular>.py` | Business rules, policy checks, the transaction (`commit`), publish after commit, `HTTPException` | `select()` or `db.execute()` — add a repository method |
| `app/repositories/<singular>.py` | Every DB query, eager loading, row locks, `flush` | `commit`, `HTTPException`, business rules |
| `app/policy.py` | Every decision on who may read, post, moderate or download | Writes; anything but reading membership, ban and friendship rows through repositories |
| `app/models/<singular>.py` | Columns, FKs, relationships, constraints | Logic |
| `app/schemas/<singular>.py` | Wire shape, field validation | DB access |
| `app/realtime/` | Connection hub, presence, the `/ws` endpoint | Business rules, DB writes |
| `app/core/config.py` | Every env var | — |

- Set a router prefix once in `api/v1/api.py`; never repeat it in route paths.
- Keep endpoint modules route-thin; split by resource before a file passes a few hundred lines.
- The hub and presence live in process memory: never run more than one worker, and never add Redis or a broker.
- Every package under `app/` and every directory under `tests/` has an `__init__.py`.

## Generics

- Repositories subclass `BaseRepository[Model, CreateSchema, UpdateSchema]` and add only entity-specific queries. Never write per-entity CRUD.
- `BaseRepository.create`/`update`/`remove` flush and never commit. The service commits once, after its last write.
- Extra repository methods take keyword-only args after `db` (`*,`).
- Generic classes use the `class Name[T]` syntax, and optional types are written `X | None`, never `Optional[X]`.
- `PaginatedResponse[T]` is the only envelope for offset lists; never `{"data": [...], "meta": {...}}` or a bare list for a paginated endpoint. Message history is the one exception: it pages by keyset (below).

## Schemas

- Per entity: `Base`, `Create(Base)`, `Update(BaseModel)` with every field optional, `InDBBase` adding `id` and timestamps, and a read schema named after the entity (import it aliased: `as <Entity>Schema`).
- In `Update`, a field whose column is not nullable rejects an explicit `null` with a validator; an explicit `null` clears only a nullable column.
- Use `model_config = ConfigDict(from_attributes=True)`, never `class Config: orm_mode`.
- Wire enums are `str, Enum` subclasses in the schema module, used directly as query params.

## Responses and pagination

- Every route declares `response_model`. Return ORM objects; never hand-build dicts.
- Everything the `response_model` reads must already be loaded when the endpoint returns: refresh after a write, eager-load relationships at the query site. An unloaded attribute read on an async session raises `MissingGreenlet`.
- Return the related data a client needs to render the response, so it never needs a second request to resolve ids (K032). Keep the id field and add the resolved object beside it.
- Create routes return `status_code=201`.
- Offset lists paginate with `skip: int = Query(0, ge=0)` and `limit: int = Query(100, ge=1, le=100)`. Never `page`/`per_page`; never clamp `limit` in the body.
- An offset list service method returns `tuple[list[T], int]` from one filtered fetch plus one count over the same filters; never `len(all_rows)`.
- Envelope: `pages = (total + limit - 1) // limit if total else 1`, `page = skip // limit + 1`, `size = len(items)`.
- Message history pages by keyset on `(chat_id, seq)` with `before_seq`/`after_seq` and `limit`; never `OFFSET` on messages.
- Every query param carries a validator: `ge=`/`le=` on numbers, `max_length=` on free text, an enum on closed sets.

## Errors

| Case | Status | Raised in |
|------|--------|-----------|
| No valid session cookie | 401 | `current_user` dependency |
| Entity not found (repository returned `None`) | 404 | service |
| Policy says no | 403 | service, after asking `app/policy.py` |
| Cross-field / semantic input conflict | 422 | endpoint, before calling the service |
| Single-field input invalid | 422 | `Query`/schema validator |
| Duplicate, illegal state transition | 409 | service |
| Upload over the size limit | 413 | service |
| Outbound dependency unreachable (SMTP, XMPP server API) | 503 | client wrapper |

- A unique constraint is the race-safe check for duplicates: catch `IntegrityError`, roll back, raise 409, on create and on update alike. A pre-check alone is a race.
- A failure after the commit (hub publish, blob unlink) never fails the request: log a warning and continue.
- No bare `except Exception` that swallows the error and returns a success shape.

## ORM

- Use SQLAlchemy's async API: `AsyncSession` with `select()`. Never `db.query()` or a sync `Session` in the app.
- Models use typed `Mapped[...]` / `mapped_column(...)` declarations.
- Never rely on a lazy load. Eager-load with `selectinload`/`joinedload` at the query site; never `lazy="joined"` on a relationship.
- A `rollback()` expires every object the session loaded, and reading one afterwards raises `MissingGreenlet`. Read the values still needed before the write, or fetch again.
- Every chat-scoped query filters on `chat_id`, and every user-scoped query on the user id; a missing scope filter is a data leak.
- Request-path sessions come only from `Depends(get_db)`, passed down as a parameter; never `SessionLocal()` in a repository. A WebSocket handler or background task opens `async with SessionLocal() as db:` for one unit of work, never for the life of a socket.
- Run blocking work (password hashing, file I/O) with `asyncio.to_thread`; never block the event loop.
- One model file per entity, imported by `models/models.py`; a model the hub misses is invisible to alembic autogenerate.
- An invariant (uniqueness, one owner per room, a size limit) is a DB constraint, not only a code check.
- `index=True` on every FK and filtered column; timestamps are DB-side (`server_default`/`onupdate`), never set in Python.
- `text()` only for bulk updates or aggregations the ORM expresses badly, with bound params, never f-string interpolation.
- One statement sees one snapshot (K023): a write that must be observed downstream goes in a separate, ordered statement in the same transaction.

## Query cost on large tables (K029)

Large means a table that grows without bound: `messages`, `attachments`, `chat_members`.

1. Scope from the table that carries `chat_id` (or the user id); never `UNION`/`OR` a second derivation path into a scope subquery.
2. One query per page, never one per row or group: collect ids, filter with `IN (...)`, dedupe and aggregate in SQL. Unread counts for a whole chat list come from one grouped query.
3. Read the `EXPLAIN (ANALYZE, BUFFERS)` plan on a database loaded with demo data before merge (procedure in the skill). Do not merge while it shows:

| Plan shows | Means |
|------------|-------|
| `Seq Scan` on a large table | The scope filter is not driving the query |
| Estimated `rows=` off from `actual rows` by >10× at a join input | The planner will pick the wrong join, usually a `UNION`/`OR` in the scope |
| `Hash` with `Batches:` > 1 or `temp written` | A large table is hashed and spilled to disk |

## Auth

- Every route depends on `current_user`, which resolves the session cookie to a user through the `sessions` table. The only routes without it are register, sign in, password reset and `/health`.
- Never authorize from anything the client sends (a user id, a role, a membership); read it from the session and the database.
- Every access decision is a function in `app/policy.py`, asked by REST services, WebSocket subscription and file download alike. A permission check written inline in an endpoint or service is a bug.
- A change that removes access (ban, removal, leave, room delete, session logout) also updates the hub after commit, in the same service function: unsubscribe or close the affected sockets.
- The WebSocket handshake authenticates with the same cookie and checks `Origin` before `accept()`; never a token in the URL.
- Uploaded files are served only through a route that asks the policy on every request; never a static mount.

## Config

- Every env var is a typed `Settings` field with a default in `core/config.py`; `os.getenv`/`os.environ` appear nowhere else. The defaults must let `docker compose up` work with no `.env` file.
- Every host, port, domain and storage path is a setting, never a literal.
- Every timeout is a setting, never a literal at the call site.
- Feature flags are `bool` fields; derived values use `@field_validator(..., mode="before")`.

## Outbound calls

- Outbound clients (mail, the XMPP server's admin API) live in `services/<target>_client.py` as a class holding its address and timeout from settings.
- Use async clients only (`httpx.AsyncClient`, `aiosmtplib`).
- A client raises a domain exception (e.g. `MailUnavailable`) that callers map to 503.

## Tests and migrations

- `tests/` mirrors `app/` (`test_repositories/`, `test_services/`, `test_api/`, `test_schemas/`) and uses the savepoint-joined `db` fixture on a throwaway PostgreSQL container; tests never connect to the compose database.
- Patch outbound SMTP and HTTP; a test that reaches a real service is broken.
- Read every autogenerated migration; add enum value changes, complex constraints, server defaults on existing rows, and column reorders by hand. A migration file gets a one-line title docstring only.
- Log with `logging`, never `print`.
