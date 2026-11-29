# Phase 8: Account Deletion and Release Readiness - Pattern Map

**Mapped:** 2026-11-29
**Files analyzed:** 22
**Analogs found:** 20 / 22

All analog paths verified git-tracked. Line numbers are from the working tree at mapping time.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|---|---|---|---|---|
| `backend/app/models/username.py` | model | CRUD | `backend/app/models/user.py` | role-match |
| `backend/app/models/user.py` (FK to usernames) | model | CRUD | itself | exact |
| `backend/migrations/versions/0012_usernames_registry.py` | migration | batch | `backend/migrations/versions/0011_create_friendships_and_user_bans.py` | exact |
| `backend/app/services/user.py` (`delete_account`, shared `create_user`) | service | CRUD + event-driven | `backend/app/services/room.py` (`delete_write_step`/`delete_room`) + `user.py::change_password` | exact |
| `backend/app/services/auth.py` (register, extract `issue_session`) | service | request-response | itself lines 64-132 | exact |
| `backend/app/repositories/user.py` (`lock`, targets) | repository | CRUD | `backend/app/repositories/room.py` (`get_for_update`) | role-match |
| `backend/app/api/v1/endpoints/users.py` (DELETE me, owned rooms) | route | request-response | itself lines 19-25 | exact |
| `backend/app/schemas/user.py` (AccountDelete, OwnedRoom) | schema | request-response | `PasswordChange` lines 83-85 | exact |
| `backend/app/schemas/events.py` (`UserDeleted`) | schema | pub-sub | `MemberLeft`/`MessageDeleted` in same file | exact |
| `backend/app/seed.py` | utility (CLI) | batch | `backend/app/services/room.py` write steps + `scripts/smoke.py` | partial |
| `backend/app/capacity.py` | utility (CLI) | streaming | `scripts/smoke.py`, `scripts/ws_smoke.py` | role-match |
| `backend/tests/test_services/test_account_deletion.py` | test | CRUD | `backend/tests/test_api/test_room_delete.py` | exact |
| `backend/tests/test_services/test_races/{conftest,test_races}.py` | test | event-driven | `backend/tests/test_services/test_pair_lock.py` | exact |
| `backend/tests/test_api/test_users.py` (+delete) | test | request-response | itself | exact |
| `backend/tests/test_services/test_seed.py` | test | batch | `backend/tests/test_services/test_pair_lock.py` (real-commit sessions) | partial |
| `frontend/src/pages/ProfilePage.tsx` | component | request-response | itself + `frontend/src/components/ConfirmDialog.tsx` | exact |
| `frontend/src/pages/LoginPage.tsx` (`account=deleted`) | component | request-response | itself line 21 | exact |
| `frontend/src/api/client.ts` (deletion flag) | utility | request-response | itself | exact |
| `frontend/src/ws/socket.ts` (gate 4401) | service | streaming | itself line 72 | exact |
| `frontend/src/ws/events.ts` (`user.deleted` handler) | service | event-driven | itself | exact |
| `README.md` | doc | n/a | none | no analog |
| `.github/workflows/ci.yml` | config | n/a | none (no `.github` dir) | no analog |

## Pattern Assignments

### `backend/app/services/user.py` `delete_account` (service, two-part write step + after-commit)

**Analog:** `backend/app/services/room.py` lines 199-231 plus `user.py` lines 17-24.

Password re-check, 403 not 401 (`user.py` 20-21):
```python
if not await verify_password(obj_in.current_password, user.password_hash):
    raise HTTPException(status_code=403, detail="Current password is incorrect")
```
Reuse room deletion write step, returns after-commit closure (`room.py` 199-231):
```python
async def delete_write_step(self, db, *, chat_id) -> AfterCommit:
    member_ids = await chat_member_repository.user_ids(db, chat_id=chat_id)
    blob_keys = await attachment_repository.storage_keys_by_chat(db, chat_id=chat_id)
    invitee_ids = await room_invitation_repository.delete_for_room(db, chat_id=chat_id)
    await chat_repository.delete_chat(db, chat_id=chat_id)
    async def after_commit() -> None: ...
    return after_commit
async def delete_room(...):
    room = await room_repository.get_for_update(db, chat_id=chat_id)
    after_commit = await self.delete_write_step(db, chat_id=chat_id)
    await db.commit()
    await run_after_commit(after_commit)
```
Leaving other rooms, after commit (`room.py` 149-151, `hub.py` 142-152):
```python
await run_after_commit(lambda: hub.revoke_membership(user.id, chat_id, MembershipCause.left))
```
Socket close: `hub.close_user(user_id, 4401)` (`hub.py` 138-140; sync, uses `user:{id}` topic). It must run before `revoke_membership` unsubscribes, or collect session ids and use `hub.close_session` (`hub.py` 134).
Events: `hub.publish(f"chat:{id}", ...)`, `hub.publish(f"user:{id}", InvitationDeleted(invitation=InvitationRef(chat_id=chat_id)))` as in `room.py` 208-212.
`run_after_commit` (`hub.py` 158-162) logs a warning and swallows; wrap each step so one failure does not skip the next (D-38).
Per RESEARCH Pattern 1: read `user.id` into a local first; lock user row, then owned rooms in `chat_id` order (Pitfall 1 lock order).

### `backend/app/services/auth.py` (shared create_user, issue_session)

Cut `register` body (lines 64-85) into a flush-only `create_user`; keep 409 mapping by constraint name (lines 77-84). Add the `usernames` PK name to the "Username already taken" branch:
```python
except IntegrityError as exc:
    await db.rollback()
    if isinstance(exc.orig, psycopg.Error):
        if exc.orig.diag.constraint_name == "uq_users_email": ...409 "Email already registered"
        if exc.orig.diag.constraint_name == "uq_users_username": ...409 "Username already taken"
    raise
```
Extract lines 107-131 of `login` (token, UA label, expiry, `delete_expired_by_user`, `user_session_repository.create`) into `issue_session`, shared with capacity setup (D-22). Rate limiter `enforce_limit` (38-46) stays in HTTP paths only.

### `backend/app/repositories/user.py` (repository)

Imports and shape (lines 1-20): `BaseRepository[User, BaseModel, BaseModel]`, keyword-only args after `db`. Lock method copies `room_repository.get_for_update` (see `backend/app/repositories/room.py`; read it before writing). Never commit/raise HTTPException here.

### `backend/app/api/v1/endpoints/users.py` (route)

Copy lines 19-25:
```python
@router.post("/me/password", status_code=204, response_model=None)
async def change_password(obj_in: PasswordChange, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await user_service.change_password(db, user=user, obj_in=obj_in)
```
Use `@router.delete("/me", status_code=204, response_model=None)` with `AccountDelete` body; owned-rooms summary route needs a `response_model` (one grouped query, K029/K032).

### `backend/app/schemas/user.py`

`AccountDelete` mirrors `PasswordChange` (83-85): `current_password: str = Field(max_length=128)`. Owned-room summary: `BaseModel` with `ConfigDict(from_attributes=True)`.

### `backend/app/schemas/events.py` (`UserDeleted`)

Copy shape of `MemberLeft`/`MessageDeleted` (lines 31-48): `type: Literal["user.deleted"] = "user.deleted"` plus a ref model `{id: int}`; add to the `ServerEvent` union (lines ~150-161, discriminator `type`). Run OpenAPI/TS type regeneration (`frontend/src/api/schema.d.ts`; `backend/tests/test_openapi.py` guards drift).

### `backend/app/models/user.py` + `models/username.py` + migration `0012`

Model style (user.py 9-22): typed `Mapped`/`mapped_column`, named constraints. Name the registry PK explicitly (`pk_usernames`). Migration style (0011, lines 1-24): one-line docstring, `revision = "0012"`, `down_revision = "0011"`, `op.create_table` with named PK, `downgrade` mirror. Backfill via `op.execute("INSERT INTO usernames SELECT username FROM users")` before adding the FK. Phase 8 also verifies FK clauses of earlier migrations (0011 cascades on friendships/user_bans/dm_pairs match D-07/D-08).

### `backend/app/seed.py` (CLI, one transaction)

Compose from `RoomService.create_write_step` (room.py 36-67) and `join_write_step` (84-113) inside one `SessionLocal()` transaction (rule file: background code opens `async with SessionLocal() as db`). After commit call the returned closure through `run_after_commit`. Bulk messages: one `text()` `INSERT ... SELECT generate_series` with bound params (rule file ORM). Users via the shared `create_user`.

### `backend/app/capacity.py` (CLI, streaming)

**Analog:** `scripts/smoke.py` lines 1-52 (stdlib `urllib`, cookie jar `Browser`, `expect`/`require`, `sys.exit("FAIL ...")`) and `scripts/ws_smoke.py` for the real `/ws` handshake with cookie and Origin. Must live under `backend/` (image is built from `./backend`). Run blocking `urllib` in `asyncio.to_thread`. Sessions through `issue_session`; data through service functions.

### Race tests

**Analog:** `backend/tests/test_services/test_pair_lock.py` lines 1-60: own `AsyncSession(engine, expire_on_commit=False, autoflush=False)` per actor, real commits, `asyncio.Event` gate by wrapping `session_a.commit` (`held_commit`), `asyncio.wait_for(reached.wait(), 5)`, then actor B as a task, uuid-suffixed names, cleanup in `finally`. Extend with the `pg_stat_activity.wait_event_type = 'Lock'` poll (RESEARCH). Engine fixture: `db_engine` in `backend/tests/conftest.py` lines 98-104; the committing fixture needs TRUNCATE cleanup (D-25 recorded K001 deviation). Note `conftest.py` autouse fixtures `fresh_login_limiter`, `fresh_hub` (27-89) already reset state.

### `backend/tests/test_services/test_account_deletion.py` / `test_users.py`

**Analog:** `backend/tests/test_api/test_room_delete.py`: imports from `tests.test_api.test_room_membership` (`make_room`, `open_socket`, `next_event`, `send`), `row_counts` helper (lines 41-46) counting per table with `select(func.count())`. Uses the savepoint `db` fixture (conftest 107-133). Copy for "no rows left in owned chat" assertions and `user.deleted`/`membership.revoked` socket assertions.

### `frontend/src/pages/ProfilePage.tsx`

Append a "Delete account" section below the form (line 82). Mutation pattern lines 12-24 (`useMutation` + `client.POST/DELETE` + `if (error) throw error`), errors via `errorMessage` (line 38). Dialog: reuse `frontend/src/components/ConfirmDialog.tsx` (props `open,onOpenChange,title,description,action,onConfirm,pending,error,trigger`); it has no password field or first-focus-on-Cancel control, so extend it (add optional children slot) rather than duplicate. Inputs copy the `<label htmlFor>` + `rounded border border-gray-300 px-2 py-1` classes (lines 45-54).

### `frontend/src/api/client.ts` + `ws/socket.ts`

`client.ts` lines 6-15: the `onResponse` 401 branch (`window.location.assign("/login?session=ended")`) is the one to gate with a module-level flag. `socket.ts` line 72: `if (event.code === 4401) endSession();` gate the same flag. After success do `window.location.assign("/login?account=deleted")`.

### `frontend/src/pages/LoginPage.tsx`

Copy line 21-22:
```tsx
{params.get("session") === "ended" && (<p className="mb-3">Your session has ended. Sign in again.</p>)}
```
for `params.get("account") === "deleted"` -> "Your account has been deleted."

### `frontend/src/ws/events.ts`

Add an idempotent `user.deleted` case beside existing `member.left` handling (read file for the cache-patching convention; tests in `events.test.ts`).

## Shared Patterns

- **Two-part write step / after-commit** (`room.py` 84-136, 199-231; `hub.py` 158-162): service commits once, then `run_after_commit`; failure logs a warning only.
- **Constraint-name 409 mapping** (`auth.py` 77-84, `room.py` 125-134): catch `IntegrityError`, `rollback()`, map `exc.orig.diag.constraint_name`.
- **Layering** (`.claude/rules/fastapi-service-architecture.md`): no `select()` in services; repositories flush only; policy decisions in `app/policy.py`.
- **Hub events**: `hub.publish(f"chat:{id}"|f"user:{id}", Event(...))`; all events are in the `ServerEvent` discriminated union.
- **Comments**: none beyond 1-2 line why (K016).

## No Analog Found

| File | Role | Reason |
|---|---|---|
| `README.md` | doc | No README exists; use CONTEXT D-28 to D-35 section order |
| `.github/workflows/ci.yml` | config | No `.github/` directory; use RESEARCH (checkout v7.0.1) |

## Metadata

**Analog search scope:** `backend/app`, `backend/tests`, `backend/migrations`, `scripts`, `frontend/src/{pages,api,ws,components}`, `docker-compose.yml`
**Files scanned:** ~25 read, full tracked listing checked
**Pattern extraction date:** 2026-11-29
