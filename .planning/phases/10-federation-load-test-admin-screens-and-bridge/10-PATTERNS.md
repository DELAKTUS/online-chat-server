# Phase 10: Federation, Load Test, Admin Screens and Bridge - Pattern Map

**Mapped:** 2026-11-29
**Files analyzed:** 22 (new or modified)
**Analogs found:** 20 / 22

All analog paths verified git-tracked (`git ls-files`). No gitignored mirror paths used.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `backend/app/api/v1/endpoints/admin.py` | controller | request-response | `backend/app/api/v1/endpoints/sessions.py` | role-match |
| `backend/app/api/v1/api.py` (modify) | route | request-response | itself, lines 3-33 | exact |
| `backend/app/services/admin.py` | service | request-response | `backend/app/services/session.py` | role-match |
| `backend/app/services/xmpp_client.py` (modify: `connected_users_info`, `incoming_s2s_number`, `outgoing_s2s_number`) | service (outbound client) | request-response | itself, lines 20-66 | exact |
| `backend/app/repositories/xmpp_archive.py` | repository (text() aggregate, no model) | batch/aggregate | `backend/app/repositories/message.py:91` (`text(` use) + `friendship.py:36` | role-match |
| `backend/app/schemas/admin.py` | model (schema) | transform | `backend/app/schemas/session.py` | role-match |
| `backend/app/policy.py` (modify: `can_view_site_admin`) | utility (policy) | request-response | `policy.py:116-125` (`can_manage_room`, `can_leave`) | exact |
| `backend/app/models/user.py` (modify: `is_admin`) | model | CRUD | itself, lines 18-24 | exact |
| `backend/migrations/versions/0013+_add_users_is_admin.py` (head is whatever Phases 2-9 leave) | migration | batch | `backend/migrations/versions/0012_create_usernames.py` | exact |
| `backend/migrations/env.py` (modify: `include_name`) | config | batch | itself, lines 1-24 | exact |
| `backend/app/core/config.py` (modify: `ADMIN_*`, `XMPP_PEER_*`, loadtest, B settings) | config | n/a | itself, lines 8-54 | exact |
| `backend/app/core/lifespan.py` (modify: admin seed) | config/startup | event-driven | itself, lines 21-33 | exact |
| `backend/app/services/auth.py` (modify only if shared fn needs a seam) / new `ensure_site_admin` | service | CRUD | `auth.py:95-119` (`create_user`) | exact |
| `backend/app/<loadtest accounts CLI>.py` (`python -m app.<name>`) | utility (CLI) | batch | `backend/app/seed.py` | exact |
| `xmpp/client/chat_xmpp/loadtest.py` | utility (driver) | event-driven / streaming | `xmpp/client/chat_xmpp/smoke.py` + `client.py` | role-match |
| `xmpp/ejabberd/ejabberd.yml` (modify: peer s2s ACL, mod_mam sql, strangers access) | config | event-driven | itself, lines 1-139; RESEARCH Pattern 1 | exact |
| `docker-compose.yml` (modify: `ejabberd-b`, `loadtest`, `loadtest-accounts`) | config | n/a | `ejabberd` and `xmpp-smoke` services, lines 47-93 | exact |
| `frontend/src/pages/AdminPage.tsx` | component (page) | request-response + polling | `frontend/src/pages/SessionsPage.tsx` | role-match |
| `frontend/src/pages/AdminPage.test.tsx` | test | request-response | `frontend/src/pages/SessionsPage.test.tsx` | exact |
| `frontend/src/components/AppLayout.tsx` (modify: Admin nav item) | component | request-response | itself, lines 69-100 | exact |
| `frontend/src/App.tsx` (modify: `/admin` route) | route | request-response | itself, lines 42-52 | exact |
| backend tests: `test_api/test_admin.py`, `test_repositories/test_xmpp_archive.py`, `test_services/test_xmpp_client.py` (extend), `test_core/test_lifespan.py` (extend), `test_migrations.py` (extend) | test | mixed | `test_api/test_sessions.py`, `test_services/test_xmpp_client.py` | exact |
| Bridge component (bridge branch only): slixmpp `ComponentXMPP` in backend process | service | event-driven | none in backend; closest `lifespan.py` task wiring + `xmpp_sync.run` | no analog |

## Pattern Assignments

### `backend/app/api/v1/endpoints/admin.py` (controller, request-response)

**Analog:** `backend/app/api/v1/endpoints/sessions.py`

**Imports pattern** (lines 1-12):
```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import RowId, current_session, current_user
from app.db.base import get_db
from app.models.user import User
...
router = APIRouter()
```

**Core pattern** (lines 15-23): route declares `response_model`, `Depends(current_user)`, `Depends(get_db)`, delegates to a service singleton; endpoint holds no logic and no `commit`.
```python
@router.get("/", response_model=PaginatedResponse[SessionSchema])
async def list_my_sessions(..., user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    rows, total = await session_service.list_for_user(db, user_id=user.id, skip=skip, limit=limit)
```
Apply: two GET routes (`/connections`, `/federation-traffic`), `response_model` = the schemas in `schemas/admin.py`, no pagination (small lists; connected-clients table is not an offset list of a large table). Register in `api/v1/api.py` the same way as lines 19-32: `api_router.include_router(admin.router, prefix="/admin", tags=["admin"])`; add `admin` to the import tuple (alphabetical, line 4).

---

### `backend/app/services/admin.py` (service, request-response)

**Analog:** `backend/app/services/session.py` (service singleton, `HTTPException`, repository calls, module-level instance lines 10, 44).

**Error pattern** — 403 from policy, 503 from outbound client exception (rule file Errors table). 404/409 shape to copy from `session.py:39-40`:
```python
if session is None:
    raise HTTPException(status_code=404, detail="Session not found")
```
Apply: `if not policy.can_view_site_admin(user): raise HTTPException(status_code=403, detail=...)`; `except XmppUnavailable: raise HTTPException(status_code=503, detail="Jabber server unavailable")`. D-19: the statistics endpoint also answers 503 when ejabberd is unreachable even though counts come from Postgres, so it must call the s2s count commands first. Import policy as `from app import policy` (as `xmpp_sync.py:7`).

---

### `backend/app/services/xmpp_client.py` (modify; outbound client)

**Analog:** itself. Add methods in the same shape as `kick`/`online_rooms`:

**Core pattern** (lines 20-30, 62-66, 110-111):
```python
async def call(self, command: str, args: dict[str, object]) -> Any:
    if not self.enabled:
        return None
    try:
        async with httpx.AsyncClient(timeout=self.timeout) as http:
            response = await http.post(f"{self.base_url}/{command}", json=args)
    except httpx.HTTPError as error:
        raise XmppUnavailable(f"{command}: {error!r}") from error
    if response.status_code != 200:
        raise XmppUnavailable(f"{command}: {response.status_code} {response.text}")
    return response.json()

async def kick(self, username: str) -> None:
    await self.call("kick_user", {"user": username, "host": self.domain})

async def online_rooms(self) -> list[str]:
    return await self.call("muc_online_rooms", {"service": self.muc_domain})
```
New: `connected_users_info` args `{}` (shape per RESEARCH Pattern 4: `jid, resource, ip, connection, uptime`), `incoming_s2s_number`/`outgoing_s2s_number` args `{}` returning bare ints. Also add the three commands to `api_permissions: "backend": what:` list in `xmpp/ejabberd/ejabberd.yml` lines 55-72 (and `remove_mam_for_user` per D-13, which belongs with the Phase 9 deletion cleanup that calls `unregister`, `xmpp_client.py:65`). Note: `call` returns `None` when `enabled` is False; callers must tolerate (`or []`, see `xmpp_sync.py:44`).

**Test analog:** `backend/tests/test_services/test_xmpp_client.py` lines 25-35 (`post` fixture mocking `httpx.AsyncClient.post`) and the `COMMANDS` parametrize list (lines 70-126): add one tuple per new command `(lambda c: c.<m>(), "<command>", {})`.

---

### `backend/app/repositories/xmpp_archive.py` (repository, aggregate)

**Analog:** `backend/app/repositories/user.py` for class/singleton layout (lines 12-31); `backend/app/repositories/message.py:91` for `text()` with bound params.

**Layout pattern** (user.py 12-31): class + module singleton, keyword-only args after `db`, `db.scalar`/`db.execute` here only.
RESEARCH "Repository" example: `traffic_by_domain(self, db, *, vhost: str)` running the Pattern 2 SQL (module-level `text(...)` constant, `:vhost` bound, never f-string). Does not subclass `BaseRepository` (no model; ejabberd owns `archive` table). Record deviation per K001. Pair with `migrations/env.py` `include_name` so alembic ignores ejabberd tables (RESEARCH Code Examples; Pitfall 3). Tests create the `archive` table from 26.09.1 DDL (RESEARCH Pattern 2 column list). K029: plan must carry the EXPLAIN check (Pitfall 5).

---

### `backend/app/schemas/admin.py` (schema, transform)

**Analog:** `backend/app/schemas/session.py` (lines 1-14).
```python
from pydantic import BaseModel, ConfigDict

class Session(BaseModel):
    id: int
    ...
    model_config = ConfigDict(from_attributes=True)
```
Apply: plain `BaseModel`s `ConnectedClient`, `S2SLink`, `DomainTraffic`, response wrappers. `from_attributes=True` only where built from ORM/Row. `X | None` for optionals.

---

### `backend/app/policy.py` (modify)

**Analog:** sync policy functions at lines 116-125.
```python
def can_manage_room(*, room: Room, user_id: int) -> bool:
    return room.owner_id == user_id
```
Add `def can_view_site_admin(*, user: User) -> bool: return user.is_admin` (keyword-only, no DB). Test in `backend/tests/test_policy.py`.

---

### `backend/app/models/user.py` + migration (model/migration)

**Analog:** `models/user.py` lines 18-24 and `migrations/versions/0012_create_usernames.py`.
```python
created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```
Add `is_admin: Mapped[bool] = mapped_column(server_default=false())` (import `false` from sqlalchemy). Migration copy header pattern (0012 lines 1-9): one-line docstring, `revision`/`down_revision` strings, `branch_labels = None`, `depends_on = None`; body per RESEARCH:
```python
"""Add users.is_admin."""
def upgrade() -> None:
    op.add_column("users", sa.Column("is_admin", sa.Boolean(), server_default=sa.false(), nullable=False))
def downgrade() -> None:
    op.drop_column("users", "is_admin")
```
Set `down_revision` to the real head at planning time (check `ls backend/migrations/versions`; later phases may add files). Read schema `schemas/user.py:105` `User(UserInDBBase)` gains `is_admin: bool`; regenerate `frontend/src/api/schema.d.ts` with `npm run gen:api`.

---

### `backend/migrations/env.py` (modify)

**Analog:** itself lines 8-23 — two `context.configure(...)` calls (offline line 11, online line 21). Add `include_name` (RESEARCH Code Examples, with type hints) and pass `include_name=include_name` to both calls.

---

### `backend/app/core/config.py` (modify)

**Analog:** lines 37-44 (XMPP block).
```python
XMPP_API_URL: str = "http://ejabberd:5281/api"
XMPP_API_TIMEOUT_SECONDS: float = 5.0
XMPP_DOMAIN: str = "a.chat.test"
```
Add typed fields with working defaults: `ADMIN_EMAIL: str = "admin@chat.test"`, `ADMIN_PASSWORD: str = "admin12345"`, load-test account password, peer domain (`b.chat.test`) as a field per D-08, any admin refresh/timeouts. Env passthrough in compose `backend.environment` uses the `${VAR:-}` empty-default convention (compose lines 25-34; `env_ignore_empty=True` on line 9 makes empty fall back to default). Add `ADMIN_EMAIL`/`ADMIN_PASSWORD` there.

---

### `backend/app/core/lifespan.py` (modify: admin seed)

**Analog:** itself lines 21-33.
```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    async with SessionLocal() as db:
        await attachment_service.sweep(db)
```
Insert the seed beside `attachment_service.sweep(db)` in the same `async with SessionLocal() as db:` unit of work (not a background task, per RESEARCH Pattern 3). Seed never fails startup: log warning and continue on 409. Test: extend `backend/tests/test_core/test_lifespan.py`.

---

### Site-admin seed and shared user creation (service, CRUD)

**Analog:** `backend/app/services/auth.py` lines 95-119 — the shared function already exists below the rate limiter:
```python
async def create_user(self, db, *, email: str, username: str, password: str) -> User:
    hashed = await hash_password(password)
    try:
        return await user_repository.create(db, obj_in={"email": email, "username": username, "password_hash": hashed})
    except IntegrityError as exc:
        await db.rollback()
        if isinstance(exc.orig, psycopg.Error):
            constraint = exc.orig.diag.constraint_name
            if constraint == "uq_users_email":
                raise HTTPException(status_code=409, detail="Email already registered") from exc
            if constraint in ("pk_usernames", "uq_users_username"):
                raise HTTPException(status_code=409, detail="Username already taken") from exc
        raise
```
Callers that commit themselves: `register` (lines 113-119) and `seed.py:43-48`. Apply to seed: look up `user_repository.get_by_username(db, username="admin")`, return if found; else `create_user(db, email=<normalized ADMIN_EMAIL>, username="admin", password=settings.ADMIN_PASSWORD)`, set `is_admin=True`, `db.commit()`; catch `HTTPException` 409, log warning, return. Reserved-name check stays in `UserCreate` (`schemas/user.py:75-80`), so passing `admin` straight to `create_user` bypasses it. Normalize email with `Email` (`schemas/user.py:60`). Hash concurrency/queue guard is inside `hash_password` (`PASSWORD_HASH_CONCURRENCY`), so a 100-account bulk loop should run sequentially.

---

### `backend/app/<loadtest accounts CLI>.py` (utility, batch)

**Analog:** `backend/app/seed.py` (exact: `python -m app.seed`, DB session, idempotent, `SystemExit(1)` on conflict).

**Entry/exit pattern** (lines 81-88):
```python
async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    async with SessionLocal() as db:
        await seed(db)

if __name__ == "__main__":
    asyncio.run(main())
```
**Conflict handling** (lines 41-48):
```python
for name in DEMO_USERS:
    try:
        users[name] = await auth_service.create_user(db, email=f"{name}@chat.test", username=name, password=DEMO_PASSWORD)
    except HTTPException as exc:
        logger.error("Demo data conflict: %s: %s", name, exc.detail)
        raise SystemExit(1) from exc
```
Difference per D-12: an existing `users` row with that name counts as success (check `user_repository.get_by_username` first; commit per user because `create_user` rollbacks on IntegrityError), a retired name (409 with no user row) names the user and exits non-zero. Tests: mirror `backend/tests/test_seed.py`. Compose runner: `loadtest-accounts` service built from `./backend`, `depends_on` backend `service_healthy`, `command: ["python","-m","app.<name>"]`, `profiles: [loadtest]`.

---

### `xmpp/client/chat_xmpp/loadtest.py` (utility, event-driven)

**Analog:** `xmpp/client/chat_xmpp/client.py` (connect/session) + `smoke.py` (CLI scripts, `sys.exit("FAIL ...")` style, `print("ok   ...")`).

**Connection pattern** (`client.py:58-89`): `connect_session(jid, password) -> Session`, with `Session.messages` capture list, `wait(predicate, seconds)`, `AuthRefused`, `CONNECT_SECONDS`. Env-driven constants at lines 12-17 (`XMPP_HOST`, `XMPP_C2S_PORT`, `XMPP_CA_FILE`). Constraint: `connect_session` is hardwired to one host/port from module constants, so the loadtest needs a host/port per side (A and B). Reuse it by parametrizing `connect_session(jid, password, host=..., port=...)` (small extension) rather than copying; per RESEARCH "reuses Phase 9 shared connect module". `ssl_context` uses `XMPP_CA_FILE` (A's cert from shared volume, `compose: ejabberd-data:/xmpp-data:ro`); B needs its own cert path/volume mount or accept-self-signed context, decide in plan.
**Sending** (`smoke.py:124`): `b.client.send_message(mto=a_bare, mbody="stranger-a", mtype="chat")`.
**Result/exit pattern** (`smoke.py:56-67`): `sys.exit(f"FAIL {step}: ...")` / `print(f"ok   {step}")`; exit code = test result (D-09, D-11). Core receive/latency design: RESEARCH Pattern 5 (`latency[direction].append(time.monotonic() - sent.pop(body))`, lost if unreceived or >30 s). Ramp 10 logins/s, flags `--clients --messages --ramp`.
B accounts: register via `docker compose exec ejabberd-b ejabberdctl register ...` equivalent; the loadtest container registers via B's admin API or in-band registration (B in-band registration stays off per D-02, so use B's `mod_http_api` `register` command with an `api_permissions` entry on B).
Build/packaging analog: `xmpp/client/Dockerfile` and `pyproject.toml` (not read in detail; planner to read before editing).

---

### `xmpp/ejabberd/ejabberd.yml` (modify)

**Analog:** itself; deltas per RESEARCH Pattern 1.

**Existing keys to change**:
- line 22 `s2s_access: none` becomes `s2s_access: s2s` with `access_rules: s2s: allow: peer` and `acl: peer: server: PEER`; add `s2s_use_starttls: optional`; add `PEER` to `define_macro` (lines 1-7) and to compose env `EJABBERD_MACRO_PEER`.
- lines 45-46 `stranger_exempt: deny: all` becomes `- allow: peer` (list items = OR; `allow: [peer, gateway]` would be AND, Pitfall 1).
- `api_permissions."backend".what` (lines 60-72): add `connected_users_info`, `incoming_s2s_number`, `outgoing_s2s_number`, `remove_mam_for_user` (confirm name in research).
- `modules:` (line 84+): add `mod_mam` (`db_type: sql`, `default: always`, `access_preferences: none`) on A only plus `sql_*` options (A only; B has no DB). Mechanism for A-only is [ASSUMED] in RESEARCH (include + `append_host_config`); probe in Wave 0. Also `mod_s2s_dialback`, `mod_s2s_bidi` per RESEARCH.
Shell side: `xmpp/ejabberd/entrypoint.sh` maps env switches (XMPP_LOCAL_FRIENDS_ONLY etc.); read it before adding the A-only include logic. Pitfall 8: bind-mounted single-file edits.

---

### `docker-compose.yml` (modify)

**Analog:** `ejabberd` service lines 47-72 and `xmpp-smoke` lines 84-93.

**`ejabberd-b`** copy `ejabberd` block: `build: ./xmpp/ejabberd`, `restart: unless-stopped`, `ports: "${XMPP_B_C2S_PORT:-5223}:5222"`, `networks.default.aliases: [b.chat.test]`, env `EJABBERD_MACRO_HOST: b.chat.test`, `EJABBERD_MACRO_PEER: a.chat.test`, `EJABBERD_MACRO_AUTH_METHOD: internal`, `XMPP_LOCAL_FRIENDS_ONLY: "false"`, own volume `ejabberd-b-data:/opt/ejabberd/database`; no `depends_on: backend` (B has no backend). Healthcheck copy lines 67-72 (interval 5s override matters, Pitfall 7). Add `ejabberd-b-data:` to `volumes:` (lines 95-98). Add `EJABBERD_MACRO_PEER: b.chat.test` to existing `ejabberd`; give A the db env for `mod_mam` SQL.
**`loadtest` / `loadtest-accounts`:** copy `xmpp-smoke` shape (build `./xmpp/client`, `profiles:` but `[loadtest]` not `[tools]`, `depends_on` with `condition: service_healthy` for both ejabberds and `service_completed_successfully` for `loadtest-accounts`).

---

### `frontend/src/pages/AdminPage.tsx` (component, request-response + 5 s polling)

**Analog:** `frontend/src/pages/SessionsPage.tsx`.

**Imports + query pattern** (lines 1-16):
```tsx
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
...
const sessions = useQuery({
  queryKey: ["sessions"],
  queryFn: async () => {
    const { data, error } = await client.GET("/api/v1/sessions/", { params: { query: { skip: 0, limit: 100 } } });
    if (error) throw error;
    return data;
  },
});
```
**Render pattern** (lines 29-55): `<main className="mx-auto mt-8 max-w-3xl p-4">`, `<h1 className="mb-4 text-xl font-semibold">`, error `<p className="text-red-600">{errorMessage(...)}`, `<table className="w-full border-collapse text-left">`, `<tr className="border-b border-gray-300">` header, `py-1` cells.
Apply: `refetchInterval: 5000` on both queries; on error with previous `data` still present, show banner "Jabber server unavailable" over last data (react-query keeps `data` on refetch error). Tabs via `Tabs` from `radix-ui` (project imports `import { DropdownMenu } from "radix-ui"` as in `AppLayout.tsx:2`); tab labels "Connection dashboard" and "Federation traffic info/statistics". Non-admin direct open: render "Not allowed" using `me?.is_admin` from `useMe`, do not fire the queries (use `enabled`). Default export, function component (as `SessionsPage`). Use index.css tokens (`border-line`, `text-accent`, `bg-panel`) seen in AppLayout.

### `frontend/src/pages/AdminPage.test.tsx` (test)

**Analog:** `frontend/src/pages/SessionsPage.test.tsx`: `vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(...))`, `renderAt(<Page />)`, `await screen.findByText(...)`, error-path test with `jsonResponse({detail}, 404)`. Read lines 1-68 (helpers `jsonResponse`, `renderAt`, from `../test-utils`) before writing; add a 503 test showing the banner over previous data and a 403/"Not allowed" test.

### `frontend/src/components/AppLayout.tsx` and `frontend/src/App.tsx` (modify)

**AppLayout analog:** lines 69-100. Insert `{me?.is_admin && <Link to="/admin">Admin</Link>}` after the Profile dropdown, still inside the flex-1 `<nav>`; D-17 wants it before "Sign out" (the Sign out button follows `</nav>` at lines 98-100, so inside `nav` end is correct). `me` already read at line 18.
**App.tsx analog:** lines 42-52: add `<Route path="/admin" element={<AdminPage />} />` inside the `AppLayout` route and the import in alphabetical position (after `AppLayout`/before `ChatPage`, lines 3-5).

---

### Backend API test (`backend/tests/test_api/test_admin.py`)

**Analog:** `backend/tests/test_api/test_sessions.py`: fixtures `signed_in_client`, `other_client`, `client` (conftest 183-209); 401 without cookie test (lines 74-77); patch outbound (rule: patch HTTP, conftest autouse `xmpp_calls` fixture at line 63 shows how). Tests: 401 anonymous, 403 non-admin, 200 admin with mocked client, 503 on `XmppUnavailable` for both endpoints, admin seed idempotence.

## Shared Patterns

### Outbound failure to 503
**Source:** `backend/app/services/xmpp_client.py:8-30` (`XmppUnavailable`), `backend/app/services/mail_client.py` (sibling client).
**Apply to:** `services/admin.py` only; the client raises, the service maps to `HTTPException(503)`.

### Policy for every access decision
**Source:** `backend/app/policy.py:116-125`; ask via `from app import policy` (`xmpp_sync.py:7`).
**Apply to:** admin endpoints and, on the bridge branch, every bridge delivery decision (`post_refusal`, `messaging_allowed` at policy.py:23-69).

### Settings-only config
**Source:** `backend/app/core/config.py` + compose `${VAR:-}` passthrough (compose lines 25-34).
**Apply to:** `ADMIN_*`, peer domain, loadtest password and timeouts; every host/port/timeout a field.

### Shared user creation
**Source:** `AuthService.create_user` (`services/auth.py:95-111`).
**Apply to:** admin seed, loadtest-accounts CLI (and `seed.py`, already). Never `register` (rate limited).

### Profiled one-shot compose services
**Source:** `docker-compose.yml:84-93` (`xmpp-smoke`, `profiles: [tools]`).
**Apply to:** `loadtest`, `loadtest-accounts` (`profiles: [loadtest]`).

### Code hygiene rules
No comments beyond 1-2 line "why", no lazy imports (K012), no docstrings beyond one-line migration title, typed `X | None`.

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| Bridge gateway (slixmpp `ComponentXMPP` in backend process, bridge branch only) | service | event-driven | No component or long-lived XMPP connection exists in `backend/`. Use RESEARCH Pattern 6 and Pitfall 6 (no auto-reconnect). Lifecycle wiring copies `lifespan.py:25-32` (`asyncio.create_task`, `add_done_callback(log_worker_exit)`, cancel+`gather` on shutdown) and retry loop from `xmpp_sync.run`. Message-create path: `services/message.py` (read before planning). |
| `include_name` Alembic filter | config | batch | No existing filter; use RESEARCH Code Examples verbatim. |

## Metadata

**Analog search scope:** `backend/app`, `backend/tests`, `backend/migrations`, `xmpp/`, `frontend/src`, `docker-compose.yml`
**Files read:** ~25
**Pattern extraction date:** 2026-11-29
**Not read (planner must read before editing):** `xmpp/ejabberd/entrypoint.sh`, `xmpp/client/Dockerfile`, `backend/app/services/message.py`, `frontend/src/pages/SessionsPage.test.tsx` lines 1-68, `backend/tests/test_seed.py`.
