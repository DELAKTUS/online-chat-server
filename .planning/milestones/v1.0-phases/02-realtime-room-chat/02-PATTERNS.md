# Phase 2: Realtime Room Chat - Pattern Map

**Mapped:** 2026-11-28
**Files analyzed:** ~60 new/modified (grouped below)
**Analogs found:** 40 / 60 (all analogs are git-tracked; no mirror paths)

Repo has only Phase 1 code (users, sessions, password reset). Backend analogs are Phase 1 files; frontend has no layout/realtime analogs beyond Phase 1 pages. Layer rules: `.claude/rules/fastapi-service-architecture.md` (endpoint -> service -> repository -> model).

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|---|---|---|---|---|
| `backend/migrations/versions/0004_create_chats.py` | migration | CRUD | `backend/migrations/versions/0002_create_sessions.py` | exact |
| `backend/app/models/{chat,chat_member,room,message,room_ban}.py` | model | CRUD | `backend/app/models/user.py`, `models/user_session.py` | exact |
| `backend/app/models/models.py` (modify) | config | - | itself (lines 1-3) | exact |
| `backend/app/repositories/{chat,chat_member,room,message,room_ban}.py` | repository | CRUD | `repositories/user_session.py` | exact |
| `backend/app/services/{room,message,chat}.py` | service | CRUD + after-commit publish | `services/auth.py` (register, IntegrityError->409), `services/session.py` | role-match |
| `backend/app/services/session.py`, `services/auth.py` (modify) | service | event-driven | themselves | exact |
| `backend/app/policy.py` | utility | request-response | none (new) | no analog |
| `backend/app/schemas/{chat,room,member,message}.py` | schema | request-response | `schemas/session.py`, `schemas/pagination.py` | exact |
| `backend/app/schemas/events.py` | schema | pub-sub | none | no analog |
| `backend/app/api/v1/endpoints/{rooms,chats,messages}.py` | route | request-response | `endpoints/sessions.py` | exact |
| `backend/app/api/v1/endpoints/sessions.py` (add DELETE) | route | CRUD | itself | exact |
| `backend/app/api/v1/api.py` (modify) | config | - | itself | exact |
| `backend/app/main.py` (ChatAPI + openapi override + ws router) | config | - | itself | partial |
| `backend/app/realtime/{__init__,hub,ws}.py` | service/endpoint | streaming | none; auth via `api/dependencies.py` | partial |
| `backend/app/core/config.py` (modify) | config | - | itself | exact |
| `backend/tests/test_api/test_{rooms,chats,messages}.py` | test | request-response | `tests/test_api/test_sessions.py` | exact |
| `backend/tests/test_{services,realtime}/...`, `test_policy.py` | test | - | `tests/conftest.py` fixtures | role-match |
| `frontend/nginx.conf` | config | streaming | itself (`/mailpit/` upgrade block) | role-match |
| `frontend/src/index.css` | config | - | itself | exact |
| `frontend/src/ws/{socket,events}.ts` | utility | streaming | `src/api/client.ts` (401 handling), `auth/useMe.ts` | partial |
| `frontend/src/state/chatStore.ts` | store | event-driven | none (zustand not installed) | no analog |
| `frontend/src/components/{TopMenu,Sidebar,RightPanel,MessageList,MessageRow,Composer,ConfirmDialog,CreateRoomDialog}.tsx` | component | request-response | `components/AppLayout.tsx` | partial |
| `frontend/src/components/AppLayout.tsx` (modify) | component | - | itself | exact |
| `frontend/src/pages/{ChatPage,PublicRoomsPage,ProfilePage,PlaceholderPage,LandingRedirect}.tsx` | page | CRUD | `pages/SessionsPage.tsx`; ProfilePage <- `pages/ChangePasswordPage.tsx` | exact |
| `frontend/src/pages/SessionsPage.tsx` (add Log out) | page | CRUD | itself | exact |
| `frontend/src/App.tsx` (routes) | config | - | itself | exact |
| frontend tests `*.test.tsx` | test | - | `pages/SessionsPage.test.tsx`, `test-utils.tsx` | exact |

Phase 2 creates neither `TopMenu.tsx` nor `ConfirmDialog.tsx` from the components row: each has one call site, so K008 keeps the top menu inline in `AppLayout.tsx` (plan 02-04) and the Leave confirmation inline in `RightPanel.tsx` (plan 02-14).

## Pattern Assignments

### Migration `0004_create_chats.py`
**Analog:** `backend/migrations/versions/0002_create_sessions.py`
Lines 1-10 header (one-line docstring only, `revision = "0004"`, `down_revision = "0003"`), 13-31 `op.create_table` with explicit `sa.ForeignKey(..., ondelete="CASCADE")`, named `UniqueConstraint`, `server_default=sa.func.now()`, `op.create_index("ix_<table>_<col>", ...)` for every FK; downgrade drops indexes then tables (34-36).
CHECK style from `models/user.py:14-15`: `CheckConstraint("username ~ '^[a-z0-9._-]{3,32}$'", name="ck_users_username_format")` -> reuse the same regex for room name (D-09); add `octet_length(text) <= 3072` (D-08/S-08). Pitfall 13: Alembic `check` ignores CHECKs; write by hand.

### Models
**Analog:** `backend/app/models/user_session.py` (lines 1-22)
```python
class UserSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (UniqueConstraint("token_hash", name="uq_sessions_token_hash"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user: Mapped[User] = relationship()
```
Typed `Mapped`, `index=True` on FKs, DB-side timestamps, named constraints. One file per entity; add each import to `models/models.py` (currently 3 import lines) or alembic and tests' `Base.metadata.create_all` (conftest.py:54) miss it.

### Repositories
**Analog:** `backend/app/repositories/user_session.py`
```python
class UserSessionRepository(BaseRepository[UserSession, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(UserSession)
    async def list_active_by_user(self, db: AsyncSession, *, user_id: int, skip: int = 0, limit: int = 100) -> list[UserSession]:
        stmt = select(UserSession).where(...).order_by(...).offset(skip).limit(limit)
        return list(await db.scalars(stmt))
    async def count_active_by_user(...)  # separate count over same filter
user_session_repository = UserSessionRepository()
```
Keyword-only args after `db`, module-level singleton, `flush` only (base.py:32-40 create flushes+refreshes, never commits). Catalog uses this offset+count pair (D-14). Message history is keyset on `(chat_id, seq)`, not OFFSET. Eager-load with `joinedload` as at line 20 for `author`/`owner`.

### Services
**Analog A (IntegrityError -> 409):** `backend/app/services/auth.py:63-84`
```python
try:
    user = await user_repository.create(db, obj_in={...})
    await db.commit()
except IntegrityError as exc:
    await db.rollback()
    if isinstance(exc.orig, psycopg.Error):
        if exc.orig.diag.constraint_name == "uq_users_username":
            raise HTTPException(status_code=409, detail="Username already taken") from exc
    raise
```
Copy for room name (`uq_rooms_name` -> "This room name is taken") and `client_msg_id` unique (409, D-34). Name the constraints in the migration/model so `constraint_name` matches.
**Analog B (list service tuple):** `services/session.py:14-21` returns `(items, total)` from fetch + count.
**Analog C (commit in service, singleton):** `services/session.py:23-28`; `logout` removes row, `commit()`. Extend `logout` and add `end_by_id` to close sockets after commit (D-39/D-41); also in `auth.py` password-reset path.
Rules: services own `commit`, then publish/subscribe after commit; after-commit failure logs warning (`logger = logging.getLogger(__name__)`, auth.py:34), never fails request (D-51). 403/404 raised in service after asking `policy`.
Long-lived sessions outside request: `async with SessionLocal() as db:` (`db/base.py:9`, used in auth.py imports line 20) - use in `/ws` handler for one unit of work only.

### Policy `app/policy.py`
No analog. Pure functions reading membership/ban rows through repositories; services and `/ws` subscription both call them (rule file Auth). Batched banned flag for catalog (D-16).

### Schemas
**Analog:** `schemas/session.py` (BaseModel + `ConfigDict(from_attributes=True)`), `schemas/pagination.py` (`PaginatedResponse[T]`). Per rule file: Base/Create/Update/InDBBase/read schema, import aliased (`Session as SessionSchema`, sessions.py:9). Name/description validators mirror `schemas/user.py` username rules (read before writing). History page shape `{items, has_more}` is not PaginatedResponse (keyset exception).
**Events union:** no analog; see RESEARCH Pattern 7 (`app/schemas/events.py`, discriminated union on `type`, `app.openapi` override).

### Endpoints
**Analog:** `backend/app/api/v1/endpoints/sessions.py` (lines 1-32)
```python
router = APIRouter()
@router.get("/", response_model=PaginatedResponse[SessionSchema])
async def list_my_sessions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    session: UserSession = Depends(current_session),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await session_service.list_for_user(db, user_id=user.id, skip=skip, limit=limit)
    ...
    pages = (total + limit - 1) // limit if total else 1
    return PaginatedResponse(items=items, total=total, page=skip // limit + 1, size=len(items), pages=pages)
```
No prefix in route path; prefix registered once in `api/v1/api.py:6-8`: `api_router.include_router(rooms.router, prefix="/rooms", tags=["rooms"])`. Catalog `q` needs `Query(max_length=100)`. Create -> `status_code=201`; leave/session delete -> 204. Catalog search escapes `%`/`_` (D-13).
DELETE `/sessions/{id}`: 404 when row not the caller's (scope by `user_id`).

### Auth dependency / `/ws` handshake
**Analog:** `backend/app/api/dependencies.py:15-24`
```python
async def current_session(request: Request, db: AsyncSession = Depends(get_db)) -> UserSession:
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    session = await session_service.resolve(db, token=token) if token else None
    if session is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
```
For `/ws`: same cookie name and `session_service.resolve`, using `websocket.cookies` and a `SessionLocal()` unit of work (not `Depends(get_db)` for socket life). Check `Origin` and close before `accept()` (D-44, D-07). Hub keyed by session id so session end closes sockets with 4401.

### main.py
**Analog:** `backend/app/main.py:7-13` (`FastAPI(...lifespan=lifespan)`, `include_router(api_router, prefix=settings.API_V1_STR)`). Phase 2: subclass/override `openapi()`, include ws router with no `/api/v1` prefix. `core/lifespan.py` is an empty `yield`; hub/writer cleanup goes here if needed.

### Tests (backend)
**Analog:** `tests/test_api/test_sessions.py` - module `URL` constant, async test funcs, fixtures `signed_in_client`, `other_client`, `client`, `db`, `user` from `conftest.py`; direct repo calls to seed (lines 40-63); assertions on envelope fields (15-16, 80-84). Savepoint `db` fixture (conftest.py:59-84) joins the session; ws tests: RESEARCH "In-loop ASGI WebSocket driver" (Pitfall 7). Patch `SessionLocal` the way conftest line 77 does for any module that opens its own session (add `realtime.ws`).

### nginx
**Analog:** `frontend/nginx.conf:12-18` (`/mailpit/` block):
```
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
```
Add `location = /ws` with these plus `proxy_read_timeout` > 20 s and Host/X-Forwarded headers like `/api/` (lines 5-10). Origin check pitfall: RESEARCH Pitfall 1.

### Frontend pages / data fetching
**Analog:** `frontend/src/pages/SessionsPage.tsx:5-15`
```tsx
const sessions = useQuery({
  queryKey: ["sessions"],
  queryFn: async () => {
    const { data, error } = await client.GET("/api/v1/sessions/", { params: { query: { skip: 0, limit: 100 } } });
    if (error) throw error;
    return data;
  },
});
```
Error render: `errorMessage(...)` from `../api/errors`, `text-red-600`. Add Log out `useMutation` per row (not current) then invalidate `["sessions"]`; mutation pattern in `AppLayout.tsx:9-19`. ProfilePage wraps the existing form from `ChangePasswordPage.tsx` (move, then delete route `/change-password`, `HomePage.tsx`).

### Frontend realtime client
**Analog (partial):** `src/api/client.ts:6-15` 401 handling: `window.location.assign("/login?session=ended")` - reuse for close code 4401 (D-40). `auth/useMe.ts` for `["me"]` query (`GET /api/v1/users/me`) used by the D-07 pre-reconnect check (stop on 401). `dropOtherUsersData` (useMe.ts:4) for removing cached chat data. Typed events from generated `schema.d.ts` (`npm run gen:api`).

### Layout / components
**Analog:** `components/AppLayout.tsx` (header `flex ... border-b border-gray-300`, `Link`, sign-out mutation, `<Outlet />`). Rework into TopMenu + Sidebar + `<Outlet/>` + RightPanel; keep signOut logic lines 7-19. Routes: add under `RequireAuth > AppLayout` in `App.tsx:38-44` (`/chats/:chatId`, `/public-rooms`, `/profile`, `/private-rooms`, `/contacts`, `/` -> LandingRedirect). Radix/virtuoso/zustand are not installed: add pinned versions from `.claude/CLAUDE.md`. Tailwind tokens: `index.css` is only `@import "tailwindcss";` -> add `@theme` (D-23).

### Frontend tests
**Analog:** `pages/SessionsPage.test.tsx`: `renderAt(<Page/>)`, `vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(body, 200))`, `findByText`; `test-utils.tsx` `sentRequest(call)` for request assertions. Pitfalls 8-9 (virtuoso jsdom, Radix DropdownMenu) in RESEARCH.

## Shared Patterns

### Commit boundary and after-commit work
Source `services/auth.py:63-84`, `services/session.py:23-25`. Repos flush; service commits once; hub subscribe/publish/close after commit; failures after commit log warning.

### Error mapping
Source `services/auth.py:76-83` (IntegrityError named-constraint -> 409), `services/user.py:14-15` (policy-like refusal -> `HTTPException(403, detail=...)`), `dependencies.py:19` (401). Exact messages are fixed in CONTEXT (D-09, D-11, D-16, D-37).

### Auth
`Depends(current_user)` on every route (`dependencies.py:23`). Never trust client ids; membership via policy.

### Pagination
`PaginatedResponse[T]` + `skip/limit` Query validators (sessions.py:17-18, 29-31) for catalog. Keyset for messages.

### Frontend API calls
`client.GET/POST` from `src/api/client.ts` with `if (error) throw error;`, query keys as arrays, `useMutation` + invalidate.

## No Analog Found

| File | Role | Data Flow | Reason |
|---|---|---|---|
| `backend/app/policy.py` | utility | request-response | no policy layer yet |
| `backend/app/realtime/hub.py`, `ws.py` | service/endpoint | streaming | no WebSocket code; use RESEARCH Patterns 1-2 |
| `backend/app/schemas/events.py` + openapi override | schema | pub-sub | no precedent; RESEARCH Pattern 7 |
| `frontend/src/state/chatStore.ts` | store | event-driven | zustand not installed |
| `frontend/src/ws/socket.ts` | utility | streaming | no socket code; RESEARCH Pattern 11 |
| Sidebar, RightPanel, MessageList, Composer, dialogs | component | - | only table/form pages exist |
| `scripts/ws_smoke.py` | script | streaming | no scripts dir |

## Metadata

**Analog search scope:** `backend/app`, `backend/tests`, `backend/migrations`, `frontend/src`, `frontend/nginx.conf` (via `git ls-files`)
**Files scanned:** ~30 read in full or first 90 lines
**Pattern extraction date:** 2026-11-28
