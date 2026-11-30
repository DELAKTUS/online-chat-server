# Phase 9: Jabber Client Access - Pattern Map

**Mapped:** 2026-11-29
**Files analyzed:** 22 (9 new backend/test, 9 modified backend/test, 4 new xmpp/compose/script)
**Analogs found:** 17 / 22 (5 have no in-repo analog: all ejabberd/Erlang/extauth/slixmpp files)

All analog paths verified git-tracked (`git ls-files`). No `xmpp/`, `ejabberd` or Phase 8 files exist yet (`backend/app/seed.py`, `create_user`, `delete_account`, `usernames` do not exist; they are specified only in `.planning/phases/08-account-deletion-and-release-readiness/08-PATTERNS.md`). Phase 9 plans must target Phase 8's planned names, flagged "(Phase 8, not yet built)" below.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|---|---|---|---|---|
| `backend/app/services/xmpp_client.py` (new) | outbound client | request-response | `backend/app/services/mail_client.py` | exact |
| `backend/app/core/config.py` (mod) | config | - | itself (SMTP + limiter fields, lines 16-29) | exact |
| `backend/app/schemas/xmpp.py` (new) | schema | request-response | `backend/app/schemas/auth.py` | role-match |
| `backend/app/api/internal/xmpp.py` (new) | route (no `/api`, secret header) | request-response | `backend/app/api/v1/endpoints/auth.py` + `backend/app/api/dependencies.py` | role-match (deviation: no `current_user`) |
| `backend/app/main.py` (mod) | config | - | itself, `include_router` line 13 | exact |
| `backend/app/services/xmpp_auth.py` or method on `AuthService` (new) | service | request-response | `AuthService.login` (`services/auth.py` 87-132) | exact |
| `backend/app/repositories/user.py` (mod) | repository | CRUD | already has `get_by_username` (line 16) | exact, nothing to add |
| `backend/app/services/xmpp_sync.py` (new) | service + background task | batch / event-driven | `backend/app/core/lifespan.py` (sweep task) + `presence.run_sweeps` | role-match |
| `backend/app/core/lifespan.py` (mod) | config | event-driven | itself, lines 20-28 | exact |
| `backend/app/services/friend_request.py` (mod, accept) | service | event-driven | itself, `accept` 127-150 | exact |
| `backend/app/services/friendship.py` (mod, remove) | service | event-driven | itself, `remove_write_step` 28-51 | exact |
| `backend/app/services/user_ban.py` (mod, ban) | service | event-driven | itself, `ban_write_step` 24-55 | exact |
| `backend/app/services/room.py` (mod: create, update_settings, delete) | service | event-driven | itself, 36-82, 153-197, 199-231 | exact |
| `backend/app/services/room_moderation.py` (mod: remove_member, unban) | service | event-driven | itself, 46-77 | exact |
| `backend/app/services/auth.py` (mod, `confirm_password_reset` kick) | service | event-driven | itself, 172-190 | exact |
| `backend/app/services/user.py` (Phase 8 `delete_account`, mod) | service | event-driven | `room.py::delete_write_step` | exact (target not built) |
| `backend/tests/test_services/test_xmpp_client.py` (new) | test | request-response | `backend/tests/test_services/test_mail_client.py` | exact |
| `backend/tests/test_api/test_xmpp_auth.py` (new) | test | request-response | `backend/tests/test_api/test_auth.py` + `conftest.py` limiter fixture | role-match |
| `backend/tests/test_services/test_xmpp_sync.py` (new) | test | batch | `backend/tests/test_core/test_lifespan.py` | role-match |
| `backend/tests/conftest.py` (mod) | test config | - | itself, `fresh_login_limiter` 24-47 | exact |
| `docker-compose.yml` (mod: `ejabberd`, `xmpp-smoke` profile) | config | - | itself (`db` healthcheck, `backend`, `web` ports, `volumes`) | role-match |
| `xmpp/client/*` smoke, `xmpp/ejabberd/*` | script / config | request-response | `scripts/smoke.py` (check/expect style) | partial |

## Pattern Assignments

### `backend/app/services/xmpp_client.py` (outbound client, request-response)

**Analog:** `backend/app/services/mail_client.py` (exact shape per rule file "Outbound calls")

**Shape to copy** (lines 9-24, 48-50): domain exception, class reading Settings in `__init__`, module singleton, transport errors mapped to the exception:
```python
class MailUnavailable(Exception):
    pass

class MailClient:
    def __init__(self) -> None:
        self.host = settings.SMTP_HOST
        self.timeout = settings.SMTP_TIMEOUT_SECONDS
...
        except (aiosmtplib.SMTPException, OSError) as error:
            raise MailUnavailable from error

mail_client = MailClient()
```
Apply: `XmppUnavailable`, `XmppClient` with `base_url` + `timeout` from Settings, one `call(command, **args)` using `httpx.AsyncClient`; non-200 or `httpx.HTTPError` raises `XmppUnavailable`. `create_room_with_opts` 400 "Room already exists" is treated as success by the caller (RESEARCH Pattern 2/3). Request shapes table is in 09-RESEARCH Pattern 2; do not re-derive.

**Settings fields** (copy style of `core/config.py` 21-29: plain typed defaults that work with no `.env`; `env_ignore_empty=True` already set so compose can pass `${VAR:-}`): add `XMPP_API_URL`, `XMPP_API_TIMEOUT_SECONDS`, `XMPP_DOMAIN="a.chat.test"`, `XMPP_MUC_DOMAIN="conference.a.chat.test"`, `XMPP_AUTH_SECRET` (default works with no `.env`), reconcile interval 300. Reuse `LOGIN_FAILURE_LIMIT` (line 18) and `LOGIN_FAILURE_WINDOW_SECONDS` (line 19); no new limit fields.

### `backend/app/services/auth.py` or new xmpp auth method (service, request-response)

**Analog:** `AuthService.login`, `backend/app/services/auth.py` 87-132. Mirror its limiter and hash-slot handling; the XMPP variant swaps the key and drops session creation.

**Limiter + hash + refund** (lines 90-106):
```python
key = f"{ip}|{email}"
enforce_limit(self.login_limiter, key, "Too many sign-in attempts")
user = await user_repository.get_by_email(db, email=email)
try:
    password_ok = await verify_password(
        obj_in.password, user.password_hash if user else DUMMY_HASH
    )
except HTTPException:
    self.login_ip_limiter.refund(ip_key)
    self.login_limiter.refund(key)
    raise
if user is None or not password_ok:
    raise HTTPException(status_code=401, detail="Invalid email or password")
self.login_limiter.clear(key)
```
Deviation for XMPP (D-04): key `f"xmpp|{username}"`, a separate `RateLimiter` instance built from the same two settings (like `login_limiter` in `AuthService.__init__` 54-56); a blocked attempt returns `False` instead of 429 (use `limiter.retry_after(key)` directly rather than `enforce_limit`, which raises); the 503 `HTTPException` from `run_in_slot` (`core/security.py` 17-30) still triggers `refund` and re-raises. Lookup via the existing `user_repository.get_by_username(db, username=username.lower())`. Add the new limiter to `conftest.py::fresh_login_limiter` (lines 24-47) or tests will leak counts across runs.

### `backend/app/api/internal/xmpp.py` + `backend/app/main.py` (route, request-response)

**Analog:** `backend/app/api/v1/endpoints/auth.py` for router/dep style (`router = APIRouter()`, `Depends(get_db)`, service call, no logic in the route); `backend/app/main.py` 13-14 for mounting:
```python
app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(ws_router)
```
Add a third `include_router(internal_router)` with no `/api` prefix. Only `/api/`, `/ws` and `/mailpit/` are proxied by `frontend/nginx.conf` (5, 12, 17), so the internal path is unreachable from the host. Secret check with `secrets.compare_digest` in a router-level dependency (no `current_user`). Deviation from the rule file layout is already recorded (RESEARCH Project Constraints).

Note `ChatAPI.openapi()` in `main.py` 12-24 and `tests/test_openapi.py`: keep the internal router out of the public OpenAPI schema (`include_in_schema=False`) so generated TS types do not change.

### `backend/app/core/lifespan.py` + `backend/app/services/xmpp_sync.py` (background task, batch)

**Analog:** `lifespan.py` 15-28.
```python
def log_sweep_exit(task: asyncio.Task[None]) -> None:
    if not task.cancelled() and (error := task.exception()):
        logger.error("Presence sweep stopped", exc_info=error)

    sweep = asyncio.create_task(presence.run_sweeps(), name="presence-sweep")
    sweep.add_done_callback(log_sweep_exit)
    yield
    sweep.cancel()
    await asyncio.gather(sweep, return_exceptions=True)
```
Apply: second named task `xmpp-reconcile`, started after the attachment sweep and never awaited before `yield` (D-22: must not block startup), cancelled and gathered on shutdown. Per-iteration `async with SessionLocal() as db:` as `lifespan` line 22 does. Catch `XmppUnavailable` inside the loop (retry until reachable, then every 300 s) and log a warning, not swallowing other errors (rule file: no bare `except Exception`). Test it like `tests/test_core/test_lifespan.py` 28-39 (tiny interval via `monkeypatch.setattr(settings, ...)`, `lifespan(app)`, `task.done()` afterwards). That test file's autouse stub pattern (17-21) must also stub the new reconcile or existing lifespan tests will try to reach ejabberd.

Policy-derived pairs: use SQL, not Python loops (K029); `repositories/friendship.py::messaging_allowed_clause` (line 11) and `policy.messaging_allowed` (policy.py 68) already express "friends and no ban either way". Reuse that clause for the allowed set; room data from `rooms` public + `room_bans` (`repositories/room_ban.py`, `repositories/room.py::list_public`).

### After-commit sync hooks in existing services (service, event-driven)

**Pattern to copy everywhere:** service commits once, then `run_after_commit(closure)`; a failing step logs a warning only (`realtime/hub.py` 158-162):
```python
async def run_after_commit(work: AfterCommit) -> None:
    try:
        await work()
    except Exception:
        logger.warning("Post-commit step failed", exc_info=True)
```
Because `run_after_commit` swallows at the closure level, a closure that makes several ejabberd calls must wrap each call so one `XmppUnavailable` does not skip the next (08-PATTERNS notes the same for deletion). Capture ids and names into locals BEFORE `db.commit()` (expired ORM attributes): see `accept` capturing `sender_id`, `recipient_name` in `accept_write_step` 90-93, and `ban()` line 59.

| Hook | Where | Excerpt to extend | ejabberd command |
|---|---|---|---|
| Friend accept | `friend_request.py::accept_write_step` after_commit (106-124) or `accept` after_commit (146-150) | `sides = ((sender_id, recipient_id, recipient_name), (recipient_id, sender_id, sender_name))` already carries both ids and usernames | `add_rosteritem` x2 |
| Unfriend | `friendship.py::remove_write_step` after_commit (39-42) | returns closure after `delete_pair`; but user ids only, no usernames, so capture usernames (`user.username`, and load friend) before commit | `delete_rosteritem` x2 |
| User ban | `user_ban.py::ban_write_step` after_commit (46-53): only when `friendship_repository.delete_pair` returned true (line 33), else no roster item exists; banned username is `banned.username` (line 59) | `delete_rosteritem` x2 |
| Unban | `user_ban.py::unban` (80-90) | nothing (D-22) |
| Room create (public only) | `room.py::create_write_step` after_commit (62-66); seed reuses this closure (Phase 8) | `create_room_with_opts`; skip when `obj_in.visibility` private |
| Rename / description | `room.py::update_settings` after_commit (188-196) | `change_room_option` title/description |
| Visibility change | same, `to_public` computed at line 164; also need `to_private` | `destroy_room` / `create_room_with_opts` |
| Room delete | `room.py::delete_write_step` after_commit (205-221); also called by Phase 8 deletion path | `destroy_room`; add a public-room check |
| Room ban | `room_moderation.py::remove_member` (55-77) creates the `room_ban` then `run_after_commit(lambda: hub.revoke_membership(...))` (line 77) | `set_room_affiliation outcast` |
| Room unban | `room_moderation.py::unban` (46-53): currently commits with no after-commit at all; add one | `set_room_affiliation none` |
| Password reset | `auth.py::confirm_password_reset` after_commit (187-190) next to `hub.close_user(ended_user_id, 4401)` | `kick_user` |
| Account deletion | Phase 8 `services/user.py::delete_account` after-commit (08-CONTEXT D-38), not yet built | `kick_user` + `unregister` + reverse `delete_rosteritem` |

Room-ban gap to note for the planner: `remove_member` bans and removal share one path, and RESEARCH Pattern 3 lists Phase 6 D-14, D-16 as the sources; confirm there is no other place that inserts a `room_bans` row (`grep room_ban_repository.create`) before wiring the outcast call. Private-room guard: outcast and MUC calls apply only to public rooms (rooms keep MUC only while public, D-23), so each hook needs the room's visibility captured before commit.

Do not add `await` of ejabberd inside the DB transaction (rule file: after commit, never fails the request).

### `backend/tests/test_services/test_xmpp_client.py` (test)

**Analog:** `backend/tests/test_services/test_mail_client.py`: `monkeypatch.delenv` fixture for settings variables (23-26), `Settings()` default assertions (41-54), mock the transport (`monkeypatch.setattr(aiosmtplib, "send", AsyncMock())`, 29-33), assert kwargs (62-70), `pytest.mark.parametrize` over transport errors expecting `MailUnavailable` (100-105). Apply with `httpx` (patch `httpx.AsyncClient.post` or use `httpx.MockTransport`); rule file: "Patch outbound SMTP and HTTP; a test that reaches a real service is broken."

For service hook tests, patch `xmpp_client` the way tests patch `mail_client` and assert the call after commit and that `XmppUnavailable` leaves the response 2xx.

### `backend/tests/test_api/test_xmpp_auth.py` (test)

Analog `backend/tests/test_api/test_auth.py` (client fixture, real PostgreSQL container via `conftest.py` imports 9-13). Cases: right password true, wrong false, unknown user false (dummy-hash path), 5 failures then true-password still false, success clears count, wrong secret 401/403, `removeuser` true only when username absent (D-02), op `setpass` / `tryregister` refused, 503 pool-full path refunds. Use `fresh_login_limiter` pattern from `conftest.py` 24-47.

### `docker-compose.yml` (config)

**Analog:** itself. Excerpts to copy:
- Healthcheck style (db, 12-16; backend, 37-41): `interval: 2s`, `timeout`, `retries`, `start_period`.
- Env pass-through style: `PUBLIC_URL: ${PUBLIC_URL:-http://localhost:${WEB_PORT:-8080}}` and `${SMTP_HOST:-}` (backend env 25-34). Use for `XMPP_PORT`.
- Published port style (web 46-47): `"${WEB_PORT:-8080}:80"`; so `"${XMPP_PORT:-5222}:5222"` and no 5269.
- `depends_on: backend: condition: service_healthy` (web 49-53): same for `ejabberd` waiting on `backend`; nothing depends on `ejabberd` (D-10, so it never blocks `web`).
- Named volumes block (57-59): add `ejabberd-data` mounted at `/opt/ejabberd/database` (D-09), and a cert location on the same volume.
- `build: ./backend` style: `build: ./xmpp/ejabberd`; network alias `a.chat.test` under `networks`/`aliases` (no existing analog; no `networks:` section in this file yet).
- Add `XMPP_*` env to the backend service so the Settings defaults can be overridden; `xmpp-smoke` under `profiles:` (no profile exists today, no analog).

### `xmpp/client/` smoke entry (script, request-response)

**Analog:** `scripts/smoke.py` (also `ws_smoke.py`, `attachments_smoke.py`). Copy: `expect(step, reply, status, contains)` / `require(step, condition, detail)` helpers printing `ok   <step>` and `sys.exit(f"FAIL ...")` (lines 34-47), run-stamped identifiers (`RUN = int(time.time())`, `USERNAME = f"smoke{RUN}"`, lines 11-14), and REST setup through `BASE` (web service URL). Differences: slixmpp instead of `urllib`; own `pyproject.toml`/`uv.lock` (D-35); trust via `ssl.create_default_context(cafile=server.crt)`.

## Shared Patterns

### After-commit, non-fatal external effects
**Source:** `backend/app/realtime/hub.py` 158-162 (`run_after_commit`), used in `friendship.py` 50-51, `user_ban.py` 74, `room.py` 81, `auth.py` 190.
**Apply to:** every sync hook above.

### Layering and architecture rules
**Source:** `.claude/rules/fastapi-service-architecture.md` (Layers table; "Outbound calls" 119-123; Errors 68-72).
**Apply to:** all backend files. Endpoint does no logic or DB query; service owns commit; repository owns queries; `XmppUnavailable` is the only domain exception, mapped to 503 only where a caller can see it (extauth endpoint), warning-only after commit.

### Background-task DB session
**Source:** `lifespan.py` 22 and `auth.py::issue_reset_token` 152-164: `async with SessionLocal() as db:`.
**Apply to:** `xmpp_sync.py`.

### Settings
**Source:** `backend/app/core/config.py` (`env_ignore_empty=True` makes `${VAR:-}` safe in compose).
**Apply to:** all new host/port/domain/timeout/secret values; defaults must work with no `.env`.

### Test isolation
**Source:** `backend/tests/conftest.py` (limiter reset autouse 24-47; hub reset 62+); tests mirror `app/`; throwaway PostgreSQL via testcontainers.
**Apply to:** all new backend tests; add the XMPP limiter to the reset fixture.

### Comments and code hygiene
Global K016: no docstrings or module comments. Existing code carries none; do not add.

## No Analog Found

| File | Role | Data Flow | Reason |
|---|---|---|---|
| `xmpp/ejabberd/Dockerfile`, `entrypoint.sh`, `compile.sh` | image build | build | Repo has only `backend/Dockerfile` (4-8 lines, `uv sync --locked`) and `frontend/Dockerfile`; no multi-stage Erlang build or entrypoint script. Use RESEARCH. |
| `xmpp/ejabberd/ejabberd.yml` | config | - | No ejabberd or YAML service config in repo. Use RESEARCH (stock-config diffs, D-30). |
| `xmpp/ejabberd/extauth.py` | extauth script (stdin/stdout, 2-byte length framed) | streaming | No stdio protocol script in repo. Script only transports to the backend; no limiter or password logic in it (RESEARCH anti-pattern). |
| `xmpp/ejabberd/mod_local_friends_only.erl` | ejabberd module | event-driven | No Erlang in repo. |
| slixmpp helper package under `xmpp/client/` | library | event-driven | No XMPP client code; `scripts/ws_smoke.py` is the closest style reference for a WebSocket-driven smoke only. |
| Phase 8 files (`backend/app/seed.py`, `create_user`, `delete_account`, `usernames` registry) | service | CRUD | Not built yet; Phase 9 hook targets are the planned names in 08-PATTERNS. Re-map once Phase 8 lands. |

## Metadata

**Analog search scope:** `backend/app/{services,core,api,repositories,main.py,policy.py}`, `backend/tests`, `docker-compose.yml`, `frontend/nginx.conf`, `scripts/`, `.claude/rules/fastapi-service-architecture.md`, `08-PATTERNS.md`
**Files scanned:** ~35
**Pattern extraction date:** 2026-11-29
