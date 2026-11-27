# Phase 1: Runnable Stack and Accounts - Pattern Map

**Mapped:** 2026-11-27
**Files analyzed:** 47 (new; repo is greenfield, nothing modified)
**Analogs found:** 31 / 47 (all from templates, none from running code)

Greenfield repo. The only "analogs" are tracked documentation templates:
- `.claude/skills/building-fastapi-services/templates.md` (T) - verified tracked via `git ls-files`
- `.claude/rules/fastapi-service-architecture.md` (R) - tracked
- `01-RESEARCH.md` (RS) - patterns and verified code for files with no template

All paths below are tracked. No gitignored mirror paths are used. Template references use section names (T = templates.md heading) because the file is prose, not source with stable line numbers.

Rule file wins over `.planning/research/ARCHITECTURE.md`. K016: no comments except 1-2 line "why". K012: top-level imports only. K025: no `# noqa`, ruff ignores live in `pyproject.toml`.

## File Classification

Paths are repository-relative, so each one matches a plan's `files_modified` entry as written.

### Backend (`backend/`)

| New File | Role | Data Flow | Closest Analog | Match |
|----------|------|-----------|----------------|-------|
| `backend/app/main.py` | composition root | request-response | T "main.py" | exact |
| `backend/app/core/lifespan.py` | lifespan | event-driven | T "Lifespan" | exact |
| `backend/app/core/config.py` | config | n/a | T "Settings" (+ RS Pattern 7 field list, Pitfall 5) | exact |
| `backend/app/core/security.py` | utility (hash, token) | transform | RS Pattern 4 (no template) | partial |
| `backend/app/core/rate_limit.py` | utility | in-memory state | RS Pattern 8 | no code analog |
| `backend/app/db/base.py` | config (engine, `get_db`) | CRUD | T "Database session" | exact |
| `backend/app/api/dependencies.py` | dependency (auth) | request-response | T "Auth dependency" | exact |
| `backend/app/api/v1/__init__.py`, `backend/app/api/v1/api.py` | route registry | n/a | T "Router registration" | exact |
| `backend/app/api/v1/endpoints/auth.py` | route | request-response | T "Endpoints" | role-match |
| `backend/app/api/v1/endpoints/users.py` | route | request-response | T "Endpoints" (get/post, 201) | role-match |
| `backend/app/api/v1/endpoints/sessions.py` | route | CRUD list | T "Endpoints" `list_my_rooms` | exact |
| `backend/app/services/auth.py` | service | CRUD + transaction | T "Service" `RoomService` | role-match |
| `backend/app/services/session.py` | service | CRUD | T "Service" + T "Auth dependency" (`resolve_user`) | role-match |
| `backend/app/services/user.py` | service | CRUD + transaction | T "Service" `RoomService` | role-match |
| `backend/app/services/mail_client.py` | outbound client | request-response | R "Outbound calls" + RS Pattern 7 | rule only |
| `backend/app/repositories/base.py` | repository base | CRUD | T "BaseRepository" | exact (copy) |
| `backend/app/repositories/user.py` | repository | CRUD | T "Concrete repository" | exact |
| `backend/app/repositories/user_session.py` | repository | CRUD | T "Concrete repository" | exact |
| `backend/app/repositories/password_reset.py` | repository | CRUD (delete-returning) | T "Concrete repository" + RS "Single-use reset token consume" | role-match |
| `backend/app/models/user.py`, `backend/app/models/user_session.py`, `backend/app/models/password_reset.py`, `backend/app/models/models.py` | model | n/a | T "Model" | exact |
| `backend/app/schemas/user.py`, `backend/app/schemas/session.py`, `backend/app/schemas/auth.py` | schema | transform | T "Schema family" | exact |
| `backend/app/schemas/pagination.py` | schema | n/a | T "PaginatedResponse" | exact (copy) |
| `backend/app/policy.py` | policy | n/a | T "Policy" | skip in Phase 1 (RS) |
| `backend/migrations/env.py`, `backend/migrations/versions/0001_create_users.py`, `backend/migrations/versions/0002_create_sessions.py`, `backend/migrations/versions/0003_create_password_resets.py`, `backend/alembic.ini` | migration | batch | T "Migrations" | partial |
| `backend/pyproject.toml` | config | n/a | T "Tool config" | exact |
| `backend/Dockerfile`, `backend/uv.lock`, `backend/.dockerignore` | build | n/a | none | none |
| `backend/tests/conftest.py` | test fixture | CRUD | T "Test db fixture" | exact |
| `backend/tests/test_migrations.py`, `backend/tests/test_api/test_auth.py`, `backend/tests/test_api/test_users.py`, `backend/tests/test_api/test_sessions.py`, `backend/tests/test_api/test_password_reset.py`, `backend/tests/test_services/test_session.py`, `backend/tests/test_services/test_mail_client.py`, `backend/tests/test_repositories/test_user.py`, `backend/tests/test_repositories/test_password_reset.py`, `backend/tests/test_schemas/test_user.py`, `backend/tests/test_core/test_rate_limit.py` | test | request-response | T "Test db fixture" (entity fixtures) | role-match |

### Infra and frontend

| New File | Role | Data Flow | Analog | Match |
|----------|------|-----------|--------|-------|
| `docker-compose.yml` | config | n/a | RS Pattern 1 | no code analog |
| `.gitattributes`, `.gitignore` | config | n/a | RS structure block | none |
| `frontend/Dockerfile`, `frontend/.dockerignore` | build | n/a | RS Pattern 1 (`web` bullet) | none |
| `frontend/nginx.conf` | config | proxy | RS Pattern 2 (verified block) | none |
| `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/index.html`, `frontend/biome.json` | config | n/a | `.claude/CLAUDE.md` pinned stack | none |
| `frontend/src/api/client.ts`, `frontend/src/api/schema.d.ts`, `frontend/src/api/errors.ts` | API client | request-response | RS Pattern 9 | none |
| `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/index.css`, `frontend/src/test-setup.ts`, `frontend/src/auth/useMe.ts`, `frontend/src/components/GuestLayout.tsx`, `frontend/src/components/AppLayout.tsx`, `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/RegisterPage.tsx`, `frontend/src/pages/ForgotPasswordPage.tsx`, `frontend/src/pages/ResetPasswordPage.tsx`, `frontend/src/pages/HomePage.tsx`, `frontend/src/pages/SessionsPage.tsx`, `frontend/src/pages/ChangePasswordPage.tsx` and their `.test.tsx` files | component | request-response | RS Pattern 9 | none |
| `scripts/smoke.py` | test script | request-response | RS "Smoke script outline" | none |

## Pattern Assignments

### `backend/app/main.py` (composition root)
**Analog:** T "main.py". Copy as is. No CORS middleware (nginx single origin).
```python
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
Phase 1 lifespan is the template's bare `yield` (no hub, no workers).

### `backend/app/core/config.py` (config)
**Analog:** T "Settings". Extend with RS Pattern 7 fields: `PUBLIC_URL`, `COOKIE_SECURE=False`, `SMTP_USERNAME/PASSWORD: str | None`, `SMTP_FROM`, `SMTP_USE_TLS`, `SMTP_START_TLS: bool | None`, `SESSION_REMEMBER_DAYS=30`, `SESSION_SHORT_HOURS=24`, `PASSWORD_RESET_HOURS=1`, limiter thresholds/windows.
```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=True, env_ignore_empty=True)
```
Add `env_ignore_empty=True` (RS Pitfall 5): compose passes `${VAR:-}` as empty string. Every host/port/timeout is a setting (R Config).

### `backend/app/db/base.py`
**Analog:** T "Database session". Copy: `create_async_engine(settings.DATABASE_URL)`, `async_sessionmaker(..., expire_on_commit=False, autoflush=False)`, `Base`, `get_db`.

### `backend/app/models/user.py`, `backend/app/models/user_session.py`, `backend/app/models/password_reset.py`, `backend/app/models/models.py`
**Analog:** T "Model" (`Room`).
```python
id: Mapped[int] = mapped_column(primary_key=True)
owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```
Phase-specific (RS Pattern 3 + "Session row with DB-side expiry"):
- `users`: CHECKs `ck_users_email_lower`, `ck_users_username_format` (`username ~ '^[a-z0-9._-]{3,32}$'`), unique indexes `uq_users_email`, `uq_users_username`.
- `sessions` (class `UserSession`): `token_hash`, `client_label`, `ip`, `expires_at` set via `func.now() + timedelta(...)` (DB clock, not Python; R ORM rule). No `last_active` column (D-05).
- `password_resets`: `token_hash`, `user_id` FK index, `expires_at`.
- `models.py` hub imports every model file (`from app.models.user import User`). The F401 ignore goes in `pyproject.toml` per-file-ignores (T "Tool config"), never inline (K025).

### `backend/app/schemas/user.py`, `backend/app/schemas/session.py`, `backend/app/schemas/auth.py`
**Analog:** T "Schema family" (`Base`/`Create`/`Update`/`InDBBase`/read; `ConfigDict(from_attributes=True)`).
Phase-specific (RS Pattern 5; copy RS Code Example "Scoped Email type"): `Email = Annotated[str, AfterValidator(_normalize_email)]`, where `_normalize_email` swaps a special-use last label (`.test`, `.local`, ...) for a same-length stand-in, validates with `email_validator.validate_email(..., check_deliverability=False, globally_deliverable=False)`, restores the label and lowercases the whole address. The relaxation stays inside this type: no `email_validator` module attribute is assigned, so every other `EmailStr` or `validate_email` call keeps refusing `.test` and `.local` (a test proves it, D-09). One "why" comment above the function. Username: one `@field_validator("username")` (after mode) lowercases, fullmatches `USERNAME_PATTERN` (`[a-z0-9._-]{3,32}`) and checks the reserved-name `frozenset` (`admin` mandatory, D-10), raising `PydanticCustomError` so the 422 msg has no "Value error, " prefix. One shared `Password = Annotated[str, Field(min_length=8, max_length=128)]` reused by register, change, reset (D-08). Login takes a bounded plain `str` email, not `EmailStr`. Session read schema fields: `id, client_label, ip, created_at, expires_at, is_current`.

### `backend/app/schemas/pagination.py`
**Analog:** T "PaginatedResponse". Copy verbatim (`class PaginatedResponse[T](BaseModel)`: `items,total,page,size,pages`). Used by `GET /sessions`.

### `backend/app/repositories/base.py`
**Analog:** T "BaseRepository". Copy verbatim: `class BaseRepository[ModelType: Base, CreateSchemaType: BaseModel, UpdateSchemaType: BaseModel]`, flush + refresh, never commit.

### `backend/app/repositories/user.py`, `backend/app/repositories/user_session.py`, `backend/app/repositories/password_reset.py`
**Analog:** T "Concrete repository" (`RoomRepository`). Keyword-only args after `db`, eager load, module-level singleton at bottom.
```python
async def get_with_owner(self, db: AsyncSession, *, room_id: int) -> Room | None:
    stmt = select(Room).where(Room.id == room_id).options(selectinload(Room.owner))
    return await db.scalar(stmt)

room_repository = RoomRepository()
```
- `user_session`: `get_by_token_hash` uses `joinedload(UserSession.user)` and `expires_at > func.now()` (RS Pattern 4, Pitfall 9). `list_active_by_user` + `count_active_by_user`, both filtered `user_id` and `expires_at > now()`, `order_by(created_at.desc())`.
- `password_reset.consume` (RS "Single-use reset token consume"):
```python
stmt = (
    delete(PasswordReset)
    .where(PasswordReset.token_hash == digest, PasswordReset.expires_at > func.now())
    .returning(PasswordReset.user_id)
)
user_id = (await db.execute(stmt)).scalar_one_or_none()
```
This is a separate statement before password update and session delete (K023), same transaction.

### `backend/app/services/auth.py`, `backend/app/services/session.py`, `backend/app/services/user.py`
**Analog:** T "Service" (`RoomService`): repository returns `None`, service raises HTTPException, commits once, `IntegrityError` to 409, singleton at bottom.
```python
except IntegrityError as exc:
    await db.rollback()
    raise HTTPException(status_code=409, detail="Room name already taken") from exc
```
Phase-specific duplicate mapping (RS "Duplicate to 409 by constraint name"): read `exc.orig.diag.constraint_name`; `uq_users_email` -> "Email already registered", `uq_users_username` -> "Username already taken", any other constraint re-raised (a CHECK name means a lowercasing bug: let it 500).
Other rules to carry:
- Hash/verify via `asyncio.to_thread` before the transaction (R ORM, RS Pitfall 12). Unknown email verifies against module-level `DUMMY_HASH`.
- Token: `secrets.token_urlsafe(32)`, store `hashlib.sha256(...).hexdigest()`.
- Rate-limit check before hash; 429 + `Retry-After`.
- Wrong current password on change: 403, not 401 (RS Pitfall 3).
- Reset confirm: consume token (404 if none), update hash, delete all user sessions, delete other tokens, one commit.
- Reset request: always same 202 body; mail queued via `BackgroundTasks` after commit; mail failure logs a warning only (R Errors).
- Read values needed after a rollback before the write (R ORM, `MissingGreenlet`).

### `backend/app/api/dependencies.py`
**Analog:** T "Auth dependency".
```python
async def current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    user = await session_service.resolve_user(db, token=token) if token else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user
```
Plan 14 shape (RS Pattern 4): `current_session` reads the cookie and resolves it through `session_service.resolve`, raising 401 "Not authenticated" when it is absent or unresolved; `current_user` depends on `current_session` and returns `session.user`. Sessions endpoint depends on both to compute `is_current`. Only register, login, reset request/confirm and `/health` omit `current_user` (R Auth).

### `backend/app/api/v1/endpoints/auth.py`, `backend/app/api/v1/endpoints/users.py`, `backend/app/api/v1/endpoints/sessions.py`
**Analog:** T "Endpoints". Router has no prefix inside the module; prefix set once in `api.py` (T "Router registration").
```python
@router.post("/", response_model=RoomSchema, status_code=201)
async def create_room(obj_in: RoomCreate, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    return await room_service.create_room(db, obj_in=obj_in, user=user)
```
- `sessions.py` list: copy `list_my_rooms` exactly (`skip: int = Query(0, ge=0)`, `limit: int = Query(100, ge=1, le=100)`, `pages = (total + limit - 1) // limit if total else 1`, `page = skip // limit + 1`).
- Register returns 201 and does not set a cookie. Login sets cookie (RS "Cookie attributes"):
```python
response.set_cookie(
    settings.SESSION_COOKIE_NAME, token,
    max_age=remember_seconds if keep_signed_in else None,
    httponly=True, samesite="lax", secure=settings.COOKIE_SECURE,
)
```
- Sign out and confirm-reset and change-password return 204; reset request returns 202. Sign out: `response.delete_cookie(name, path="/")`.
- Client IP from `request.client.host` (uvicorn `--proxy-headers`; nginx overwrites `X-Forwarded-For`).
- Cookie `max_age` and row `expires_at` come from the same setting (K021).

### `backend/app/services/mail_client.py`
**Analog:** none in code. Follow R "Outbound calls" + RS Pattern 7: `class MailClient` with address and timeout from settings, async `send_reset(to, link)` via `aiosmtplib.send(message, hostname, port, username, password, use_tls, start_tls, timeout)`, raises `MailUnavailable` on `aiosmtplib.SMTPException`/`OSError`. Plain text plus HTML alternative with real `<a>`. Link: `${PUBLIC_URL}/reset-password#token=<token>`.

### `backend/app/core/rate_limit.py`
**Analog:** none. Use RS Pattern 8: `dict[str, deque[float]]` of `time.monotonic()`, `retry_after(key) -> int`, `record`, `clear`; two instances (sign-in keyed on (IP, email), 5 failures/300 s; reset keyed on email, 3/900 s). Tests swap fresh instances via fixture (RS Pitfall 10).

### `backend/pyproject.toml`
**Analog:** T "Tool config". Copy pytest asyncio session-loop block, bugbear `extend-immutable-calls`, `per-file-ignores` for `backend/app/models/models.py`. Dependencies pinned per `.claude/CLAUDE.md` (`sqlalchemy[asyncio]`, `psycopg[binary,pool]`, `pwdlib[argon2]`, `aiosmtplib`, `ua-parser`, `email-validator`, `testcontainers`).

### `backend/migrations/env.py`, `backend/migrations/versions/0001_create_users.py`, `backend/migrations/versions/0002_create_sessions.py`, `backend/migrations/versions/0003_create_password_resets.py`, `backend/alembic.ini` and the entrypoint
**Analog:** T "Migrations". Autogenerate, read the file, add CHECK constraints and DB-side defaults by hand (R Tests and migrations). One-line title docstring only. Runs from compose `command: sh -c "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"` (RS Pattern 1).

### `backend/tests/conftest.py` and every file under `backend/tests/`
**Analog:** T "Test db fixture". Copy `database_url` (PostgresContainer `postgres:18-alpine`, `driver="psycopg"`), session-scoped `db_engine`, savepoint `db` fixture (`join_transaction_mode="create_savepoint"`, override `get_db`), `client` (`ASGITransport`). Entity fixtures commit (so a 409 rollback keeps them).
Gotchas to encode in tests:
- Read `user.id` into a local before a rolling-back request (`MissingGreenlet`).
- Savepoint fixture freezes `now()`: expiry tests cannot rely on elapsed time (RS Pitfall 8); set `expires_at` in the past explicitly.
- Patch `MailClient`/`aiosmtplib`; fresh rate-limiter fixture.
- Concurrent reset-confirm test (RS flags single-use as unverified).
- Tests mirror `backend/app/`: `backend/tests/test_repositories/`, `test_services/`, `test_api/`, `test_schemas/`, `test_core/`, each with `__init__.py`.

### `docker-compose.yml`
**Analog:** none in repo. Use RS Pattern 1 (verified): services `db` (postgres:18-alpine, volume at `/var/lib/postgresql`, `pg_isready` healthcheck), `mailpit` (`axllent/mailpit:v1.34.0`, `MP_WEBROOT=/mailpit/`), `backend` (Python urllib healthcheck on `/health`, `depends_on db service_healthy`), `web` (depends on backend and mailpit healthy). Only `web` publishes `"${WEB_PORT:-8080}:80"`. Pass only `PUBLIC_URL, COOKIE_SECURE, SMTP_*` with inline defaults.

### `frontend/nginx.conf`
**Analog:** none in repo. Copy RS Pattern 2 verified block: `location /api/` with `proxy_set_header X-Forwarded-For $remote_addr;` (not `$proxy_add_x_forwarded_for`), `location /mailpit/` with Upgrade headers, `location /` with `try_files $uri /index.html;`. Do not add `/ws` or `client_max_body_size` (later phases).

### Frontend (`frontend/src/**`)
**Analog:** none. Follow RS Pattern 9: routes `/login /register /forgot-password /reset-password / /sessions /change-password`; `openapi-fetch` with `baseUrl: ""`; 401 middleware sends the browser to `/login?session=ended` except for `/api/v1/auth/login` and `/api/v1/users/me` (plan 05); commit `schema.d.ts` generated from `app.openapi()` dump; username `onChange` lowercases; checkbox "Keep me signed in" checked by default; exact labels from CONTEXT specifics; reset token read from `useLocation().hash`; forgot-password confirmation links the inbox named by the reset answer's `inbox_url`, only when it is a string (plans 15 and 10). React Router declarative mode, TanStack Query, Tailwind per `.claude/CLAUDE.md`. No Radix in this phase.

### `scripts/smoke.py`
**Analog:** none. Follow RS "Smoke script outline" (stdlib `urllib` + `http.cookiejar`). Mailpit single-message endpoint path is unverified; confirm when writing.

## Shared Patterns

### Layering and transactions
**Source:** R "Layers", T "Service". Endpoint -> service -> repository. Only services `commit`; repositories `flush`; no `select()` outside repositories; no inline permission checks.
**Apply to:** all backend files.

### Error contract
**Source:** R "Errors". 401 only from `current_user`; 404 repository `None`; 409 via `IntegrityError` after `rollback`; 422 validators; 503 `MailUnavailable`; 429 limiter (RS). Never a bare `except Exception` returning success.

### Typed async ORM
**Source:** R "ORM". `Mapped[...]`, `AsyncSession`, `selectinload`/`joinedload` at query site, `X | None` not `Optional`, `class Name[T]` generics, `index=True` on FKs, DB-side timestamps, `asyncio.to_thread` for hashing.

### Settings, no literals
**Source:** T "Settings", R "Config". Every env var typed with default; `os.getenv` nowhere; timeouts, hosts, lifetimes are settings.

### Imports
**Source:** T Service/Endpoints. Absolute `from app....` imports at module top; schema read model imported aliased (`from app.schemas.room import Room as RoomSchema`). Hook `.claude/hooks/no-lazy-imports.py` enforces K012.

## No Analog Found

| File | Role | Reason |
|------|------|--------|
| `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.gitattributes`, `.gitignore`, `.dockerignore` | infra | No infra exists; use RS Pattern 1 |
| `frontend/nginx.conf` | proxy config | Use RS Pattern 2 |
| All of `frontend/src/**`, `frontend/package.json`, `frontend/vite.config.ts` | React SPA | No frontend code; use RS Pattern 9 and `.claude/CLAUDE.md` stack |
| `backend/app/core/rate_limit.py`, `backend/app/core/security.py` | utility | No template; use RS Patterns 4 and 8 |
| `backend/app/services/mail_client.py` | outbound client | Rule only; use RS Pattern 7 |
| `scripts/smoke.py` | verification | Use RS outline |
| Package `__init__.py` files, `backend/.python-version`, `backend/migrations/script.py.mako` | package marker, pin, generator template | Empty, one line, or written by `alembic init` |

## Notes for planner

- `backend/app/policy.py`: skip in Phase 1 unless skeleton needs the module (RS, K006).
- Template `Room` examples are shape only; real columns come from RS Pattern 3.
- Template `can_read_room`/membership policy has no Phase 1 use; every Phase 1 check is "row belongs to `current_user`".

## Metadata

**Analog search scope:** whole repo (`git ls-files`: 26 tracked files, no app code), `.claude/skills`, `.claude/rules`
**Files scanned:** CONTEXT, RESEARCH, templates.md, fastapi-service-architecture.md
**Pattern extraction date:** 2026-11-27
