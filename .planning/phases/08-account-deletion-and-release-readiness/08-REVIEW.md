---
phase: 08-account-deletion-and-release-readiness
reviewed: 2026-11-29T10:10:00Z
depth: standard
files_reviewed: 56
files_reviewed_list:
  - backend/app/api/v1/endpoints/users.py
  - backend/app/repositories/room.py
  - backend/app/repositories/user.py
  - backend/app/schemas/user.py
  - backend/app/services/user.py
  - backend/app/services/attachment.py
  - backend/app/services/message.py
  - backend/app/models/models.py
  - backend/app/models/user.py
  - backend/app/models/username.py
  - backend/app/services/auth.py
  - backend/migrations/versions/0012_create_usernames.py
  - backend/app/repositories/friendship.py
  - backend/app/schemas/events.py
  - backend/app/repositories/room_invitation.py
  - backend/app/services/friend_request.py
  - backend/app/services/room_invitation.py
  - backend/app/services/user_ban.py
  - backend/app/seed.py
  - backend/app/repositories/chat.py
  - backend/app/repositories/message.py
  - backend/app/capacity.py
  - backend/tests/test_api/test_users.py
  - backend/tests/test_services/test_races/__init__.py
  - backend/tests/test_services/test_races/conftest.py
  - backend/tests/test_services/test_races/test_room_races.py
  - backend/tests/test_api/test_attachment_access.py
  - backend/tests/test_api/test_auth.py
  - backend/tests/test_migrations.py
  - backend/tests/test_repositories/test_password_reset.py
  - backend/tests/test_services/test_message.py
  - backend/tests/test_api/test_account_deletion.py
  - backend/tests/test_openapi.py
  - backend/tests/conftest.py
  - backend/tests/test_services/test_account_deletion.py
  - backend/tests/test_services/test_races/test_account_races.py
  - backend/tests/test_seed.py
  - scripts/explain_plans.py
  - backend/tests/test_services/test_auth.py
  - frontend/src/pages/LoginPage.test.tsx
  - frontend/src/pages/ProfilePage.test.tsx
  - frontend/src/api/client.ts
  - frontend/src/api/schema.d.ts
  - frontend/src/components/ConfirmDialog.tsx
  - frontend/src/pages/LoginPage.tsx
  - frontend/src/pages/ProfilePage.tsx
  - frontend/src/api/client.test.ts
  - frontend/src/ws/socket.test.ts
  - frontend/src/ws/socket.ts
  - frontend/src/pages/ChatPage.test.tsx
  - frontend/src/ws/events.test.ts
  - frontend/src/ws/events.ts
  - frontend/src/pages/ContactsPage.test.tsx
  - frontend/src/rooms/ManageRoomDialog.test.tsx
  - README.md
  - .github/workflows/ci.yml
findings:
  critical: 0
  warning: 3
  info: 4
  total: 7
  necessity: 0
status: issues_found
---

# Phase 8: Code Review Report

**Reviewed:** 2026-11-29T10:10:00Z
**Depth:** standard
**Files Reviewed:** 56 (the backend, frontend, script, README and CI files the phase touched; test files read for reliability only)
**Status:** issues_found

## Summary

The account-deletion path is sound. I traced `UserService.delete_account`, the lock order (owned rooms, then the user row, then a re-read of owned ids), the deadlock retry, the post-commit fan-out (`close`, `revoke_membership`, `user.deleted`, invitation cancellation) and the FK actions on every table that references `users`. Findings:

- The username registry (`usernames` + `fk_users_username`, migration 0012) is consistent with the models, the backfill and the seed path.
- Lock ordering, the retry loop and the 409 exhaustion path match the race tests.
- Frontend, ruff, mypy (`app/`), biome, tsc, vitest (29 files, 535 tests) all pass. `schema.d.ts` is byte-identical to a fresh `openapi-typescript` run against the current backend OpenAPI.
- The orchestrator's Pyright note: `Row[int, int]` in `room_invitation.py` is correct (SQLAlchemy 2.1.9 makes `Row` variadic) and Pyright does not flag it. The real mistake is the opposite annotation in `room.py` and `services/user.py` (WR-03). The `Aftermath` attribute errors are real but test-only (IN-02).
- Dialog survival after deletion, the permanent retirement of the username and the 4401 handling in the deleting tab follow D-04, D-08 and D-10 and are not findings.
- The deferred 1013 overflow is not made worse by this phase: `user.deleted` adds one frame per socket per deletion.
- Necessity (standard): no impossible-state guards found. The `set(owned) != set(locked)` re-check and the deadlock retry are each proven reachable by a race test.

No blockers. One security-hardening gap on the new endpoint and one data-loss-adjacent UX gap in the new dialog.

## Warnings

### WR-01: Account deletion and password change verify the current password with no attempt limit

**File:** `backend/app/services/user.py:40-42` (also `:34-35`), `backend/app/api/v1/endpoints/users.py:20-34`
**Issue:** `DELETE /users/me` and `POST /users/me/password` accept any number of wrong `current_password` values for a valid session. Login is throttled per IP and per IP+email (`auth_service.login_limiter`, `login_ip_limiter`), but these two endpoints reuse `verify_password` without `enforce_limit`. A session-cookie thief, or a shared browser, can brute-force the real password here without tripping any limiter (the only brake is the 503 hash-queue cap, which is not a rate limit). Cracking the password turns a revocable session into permanent access, which the Sessions screen exists to prevent. The new delete endpoint is one more guess oracle added in this phase.
**Fix:** Key a limiter on the authenticated user id and clear it on success, e.g. in `AuthService`:
```python
self.password_check_limiter = RateLimiter(settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS)
```
and in both service methods call `enforce_limit(auth_service.password_check_limiter, f"password|{user.id}", "Too many attempts")` before `verify_password`, then `.clear(key)` when it passes. Add one test that the Nth wrong password returns 429.

### WR-02: Delete-account dialog lets the user confirm while the owned-rooms warning is loading or has failed

**File:** `frontend/src/pages/ProfilePage.tsx:15-23,133-149`, `frontend/src/components/ConfirmDialog.tsx:46-53`
**Issue:** The list of rooms that will be destroyed with all messages and files comes from the `owned-rooms` query, rendered only in the `ownedRooms.data` branch. While the query is pending, or if it fails, nothing is rendered in its place: no spinner, no error, and the only static copy says "You will leave every other room". The confirm button is enabled in both states (`disabled={pending}` only reflects the DELETE). A user on a slow or failing connection can therefore irreversibly delete rooms with messages and files without ever being told this happens. `ownedRooms.isError` is never read.
**Fix:** Block confirmation until the list is known and surface a failure:
```tsx
pending={remove.isPending || !ownedRooms.isSuccess}
error={remove.isError ? errorMessage(remove.error) : ownedRooms.isError ? "Could not load your rooms. Close and try again." : null}
```
Add a test with a failing `owned-rooms` response that asserts the confirm button stays disabled and the error shows.

### WR-03: `Row[tuple[...]]` return annotations contradict SQLAlchemy 2.1's variadic `Row`

**File:** `backend/app/repositories/room.py:54-56`, `backend/app/services/user.py:99`
**Issue:** In SQLAlchemy 2.1.9 `Row` is `Generic[Unpack[_Ts]]` (`sqlalchemy/engine/row.py:46`), so `select(Room.chat_id, Room.name, member_count)` yields `Row[int, str, int]`. The code annotates `list[Row[tuple[int, str, int]]]`, which means a one-column row holding a tuple. Pyright reports `room.py:64: list[Row[int, str, int]] is not assignable to list[Row[tuple[int, str, int]]]`. Mypy does not catch it because the project runs it on `app/` only and `list(...)` widens. The annotation lies to callers and to the endpoint's `response_model` reader. (`room_invitation.py:38` `Row[int, int]` is the correct form.)
**Fix:**
```python
async def owned_summary(...) -> list[Row[int, str, int]]:
```
and the same `list[Row[int, str, int]]` in `UserService.owned_rooms`.

## Info

### IN-01: The delete dialog can be cancelled while the DELETE request is already in flight

**File:** `frontend/src/pages/ProfilePage.tsx:117-121`, `frontend/src/components/ConfirmDialog.tsx:43-45`
**Issue:** Cancel, Escape and the overlay stay active while `remove.isPending`. `onOpenChange(false)` closes the dialog and calls `remove.reset()`, but the request still completes, the account is deleted and the page navigates to `/login?account=deleted`. The user sees "cancelled" and then loses the account.
**Fix:** Ignore close requests while pending: `onOpenChange={(next) => { if (remove.isPending) return; ... }}` and set `disabled={pending}` on `AlertDialog.Cancel`.

### IN-02: Ad-hoc attributes on `Aftermath` and `act() -> object` make the new tests fail Pyright

**File:** `backend/tests/test_services/test_account_deletion.py:71-111`, `backend/tests/test_services/test_races/test_room_races.py:26-29,74,129`, `test_account_races.py:100,125,240`
**Issue:** `class Aftermath: pass` gets `keep`, `attachment_id`, `dialog`... assigned from outside (17 Pyright errors); `act()` returns `object`, so `room.chat_id` and `session.get(User, id)` (`User | None`) are untyped at use. The project gate (mypy on `app/` only) hides this, but the rule is typed code (K014).
**Fix:** Make `Aftermath` a `@dataclass` (or a `SimpleNamespace`) built once at the end of the fixture; make `act` generic (`async def act[T](engine, actor: tuple[int, Callable[[AsyncSession, User], Awaitable[T]]]) -> T`).

### IN-03: Two concurrency tests prove "waits for the lock" with a fixed sleep

**File:** `backend/tests/test_services/test_message.py:119-121`, `backend/tests/test_repositories/test_password_reset.py:37-39`
**Issue:** Both start a task, `await asyncio.sleep(0.2-0.3)`, then assert `not task.done()`. If the lock were missing but the task were slow (loaded CI runner), the assertion still passes and the test stops detecting the regression (K020). The phase's own race tests already have `wait_for_lock(pid)`, which polls `pg_stat_activity` and is deterministic.
**Fix:** Reuse the `wait_for_lock` approach (capture the waiting session's `pg_backend_pid()` and assert `wait_event_type == 'Lock'`) instead of sleeping.

### IN-04: `owned_summary` has no ORDER BY; `explain_plans.py` runs `VACUUM FULL` on whatever database it is pointed at

**File:** `backend/app/repositories/room.py:63`, `scripts/explain_plans.py:274-281`
**Issue:** (a) The owned-rooms list shown in the delete dialog comes back in heap order; it can reorder between opens, and the test works around it by sorting. (b) `reset_dead_tuples` takes an ACCESS EXCLUSIVE lock and rewrites `users`, `messages`, `attachments` and more on the configured `DATABASE_URL`; the only guard is `random_page_cost == 4`, so it will run against a live dev database that holds real data.
**Fix:** (a) `.order_by(Room.name, Room.chat_id)`. (b) Refuse unless a dedicated database name (for example ending in `_plans`) is configured, or document that the script needs a throwaway database.

---

_Reviewed: 2026-11-29T10:10:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
