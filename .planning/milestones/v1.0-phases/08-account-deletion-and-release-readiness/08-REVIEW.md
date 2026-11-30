---
phase: 08-account-deletion-and-release-readiness
reviewed: 2026-11-29T10:30:00Z
depth: standard
iteration: 2
files_reviewed: 7
files_reviewed_list:
  - backend/app/services/auth.py
  - backend/app/services/user.py
  - backend/tests/conftest.py
  - backend/tests/test_api/test_users.py
  - frontend/src/pages/ProfilePage.test.tsx
  - frontend/src/pages/ProfilePage.tsx
  - backend/app/repositories/room.py
findings:
  critical: 0
  warning: 4
  info: 5
  total: 9
  necessity: 0
open:
  critical: 0
  warning: 1
  info: 5
  total: 6
status: issues_found
---

# Phase 8: Code Review Report

**Reviewed:** 2026-11-29T10:30:00Z
**Depth:** standard
**Files Reviewed:** 7 (iteration 2: only the changes from fix commits 94dade7, 27e157e, eada4ec; iteration 1 covered 56 files)
**Status:** issues_found

## Summary

Iteration 2 re-reviewed the three fix commits against their findings.

- **WR-01 fixed.** `UserService.check_current_password` records the attempt before the hash, refunds on a 503, clears on success, and both `delete_account` and `change_password` use it. `enforce_limit` and `RateLimiter.refund/clear` behave as the login path does. No import cycle (`services/auth` does not import `services/user`). The conftest autouse fixture resets the new limiter. No other test sends wrong passwords repeatedly. The 5 per 300 s limit is shared across both endpoints per user, as the fixer noted. Only the untested refund branch remains (IN-05).
- **WR-02 closed for loading and error states, with one hole.** Confirm is disabled until the query succeeds and a load error shows a message. A cached success from an earlier open keeps `isSuccess` true during the refetch, so confirm re-enables on a stale list (WR-04, new).
- **WR-03 fixed.** `list[Row[int, str, int]]` matches SQLAlchemy 2.1.9's variadic `Row` and `room_invitation.py`. `Row` is still used in both files; annotation-only change.

Open: WR-04 (new), IN-01 to IN-04 (untouched, out of scope for the fix pass), IN-05 (new).

No critical issues.

## Warnings

### WR-01: Account deletion and password change verify the current password with no attempt limit

**Status:** fixed (94dade7, verified iteration 2)

**File:** `backend/app/services/user.py:40-42` (also `:34-35`), `backend/app/api/v1/endpoints/users.py:20-34`
**Issue:** `DELETE /users/me` and `POST /users/me/password` accept any number of wrong `current_password` values for a valid session. Login is throttled per IP and per IP+email (`auth_service.login_limiter`, `login_ip_limiter`), but these two endpoints reuse `verify_password` without `enforce_limit`. A session-cookie thief, or a shared browser, can brute-force the real password here without tripping any limiter (the only brake is the 503 hash-queue cap, which is not a rate limit). Cracking the password turns a revocable session into permanent access, which the Sessions screen exists to prevent. The new delete endpoint is one more guess oracle added in this phase.
**Fix:** Key a limiter on the authenticated user id and clear it on success, e.g. in `AuthService`:
```python
self.password_check_limiter = RateLimiter(settings.LOGIN_FAILURE_LIMIT, settings.LOGIN_FAILURE_WINDOW_SECONDS)
```
and in both service methods call `enforce_limit(auth_service.password_check_limiter, f"password|{user.id}", "Too many attempts")` before `verify_password`, then `.clear(key)` when it passes. Add one test that the Nth wrong password returns 429.

### WR-02: Delete-account dialog lets the user confirm while the owned-rooms warning is loading or has failed

**Status:** fixed (27e157e, verified iteration 2; residual stale-cache gap tracked as WR-04)

**File:** `frontend/src/pages/ProfilePage.tsx:15-23,133-149`, `frontend/src/components/ConfirmDialog.tsx:46-53`
**Issue:** The list of rooms that will be destroyed with all messages and files comes from the `owned-rooms` query, rendered only in the `ownedRooms.data` branch. While the query is pending, or if it fails, nothing is rendered in its place: no spinner, no error, and the only static copy says "You will leave every other room". The confirm button is enabled in both states (`disabled={pending}` only reflects the DELETE). A user on a slow or failing connection can therefore irreversibly delete rooms with messages and files without ever being told this happens. `ownedRooms.isError` is never read.
**Fix:** Block confirmation until the list is known and surface a failure:
```tsx
pending={remove.isPending || !ownedRooms.isSuccess}
error={remove.isError ? errorMessage(remove.error) : ownedRooms.isError ? "Could not load your rooms. Close and try again." : null}
```
Add a test with a failing `owned-rooms` response that asserts the confirm button stays disabled and the error shows.

### WR-03: `Row[tuple[...]]` return annotations contradict SQLAlchemy 2.1's variadic `Row`

**Status:** fixed (eada4ec, verified iteration 2)

**File:** `backend/app/repositories/room.py:54-56`, `backend/app/services/user.py:99`
**Issue:** In SQLAlchemy 2.1.9 `Row` is `Generic[Unpack[_Ts]]` (`sqlalchemy/engine/row.py:46`), so `select(Room.chat_id, Room.name, member_count)` yields `Row[int, str, int]`. The code annotates `list[Row[tuple[int, str, int]]]`, which means a one-column row holding a tuple. Pyright reports `room.py:64: list[Row[int, str, int]] is not assignable to list[Row[tuple[int, str, int]]]`. Mypy does not catch it because the project runs it on `app/` only and `list(...)` widens. The annotation lies to callers and to the endpoint's `response_model` reader. (`room_invitation.py:38` `Row[int, int]` is the correct form.)
**Fix:**
```python
async def owned_summary(...) -> list[Row[int, str, int]]:
```
and the same `list[Row[int, str, int]]` in `UserService.owned_rooms`.

### WR-04: Confirm re-enables on cached owned-rooms data, so the destruction warning can list stale rooms

**Status:** open (new, iteration 2)
**File:** `frontend/src/pages/ProfilePage.tsx:15-23,125`, `frontend/src/main.tsx:8`
**Issue:** The WR-02 fix gates confirm on `!ownedRooms.isSuccess`. The app's `QueryClient` uses defaults (`staleTime: 0`, `gcTime` 5 min) and `useQuery` stays mounted for the page's life, so after the first successful open the `["owned-rooms"]` data is cached. Reopening the dialog (or returning to Profile within 5 min) flips `enabled` to true: the query refetches in the background, but `isSuccess` stays true the whole time. Confirm is enabled immediately and the list shown is the previous snapshot. A room the user created after the first open is missing from the warning, and the user can irreversibly delete it without being told. The server deletes whatever it owns under lock, so the UI is the only place the mismatch shows. This is the same failure WR-02 described, reachable through the cache instead of the loading state.
**Fix:** Treat any in-flight fetch as pending:
```tsx
pending={remove.isPending || !ownedRooms.isSuccess || ownedRooms.isFetching}
```
(or give the query `gcTime: 0`). Add a test that opens the dialog twice with a changed response and asserts confirm stays disabled until the second response lands.


## Info

### IN-01: The delete dialog can be cancelled while the DELETE request is already in flight

**Status:** open (out of scope for the fix pass)

**File:** `frontend/src/pages/ProfilePage.tsx:117-121`, `frontend/src/components/ConfirmDialog.tsx:43-45`
**Issue:** Cancel, Escape and the overlay stay active while `remove.isPending`. `onOpenChange(false)` closes the dialog and calls `remove.reset()`, but the request still completes, the account is deleted and the page navigates to `/login?account=deleted`. The user sees "cancelled" and then loses the account.
**Fix:** Ignore close requests while pending: `onOpenChange={(next) => { if (remove.isPending) return; ... }}` and set `disabled={pending}` on `AlertDialog.Cancel`.

### IN-02: Ad-hoc attributes on `Aftermath` and `act() -> object` make the new tests fail Pyright

**Status:** open (out of scope for the fix pass)

**File:** `backend/tests/test_services/test_account_deletion.py:71-111`, `backend/tests/test_services/test_races/test_room_races.py:26-29,74,129`, `test_account_races.py:100,125,240`
**Issue:** `class Aftermath: pass` gets `keep`, `attachment_id`, `dialog`... assigned from outside (17 Pyright errors); `act()` returns `object`, so `room.chat_id` and `session.get(User, id)` (`User | None`) are untyped at use. The project gate (mypy on `app/` only) hides this, but the rule is typed code (K014).
**Fix:** Make `Aftermath` a `@dataclass` (or a `SimpleNamespace`) built once at the end of the fixture; make `act` generic (`async def act[T](engine, actor: tuple[int, Callable[[AsyncSession, User], Awaitable[T]]]) -> T`).

### IN-03: Two concurrency tests prove "waits for the lock" with a fixed sleep

**Status:** open (out of scope for the fix pass)

**File:** `backend/tests/test_services/test_message.py:119-121`, `backend/tests/test_repositories/test_password_reset.py:37-39`
**Issue:** Both start a task, `await asyncio.sleep(0.2-0.3)`, then assert `not task.done()`. If the lock were missing but the task were slow (loaded CI runner), the assertion still passes and the test stops detecting the regression (K020). The phase's own race tests already have `wait_for_lock(pid)`, which polls `pg_stat_activity` and is deterministic.
**Fix:** Reuse the `wait_for_lock` approach (capture the waiting session's `pg_backend_pid()` and assert `wait_event_type == 'Lock'`) instead of sleeping.

### IN-04: `owned_summary` has no ORDER BY; `explain_plans.py` runs `VACUUM FULL` on whatever database it is pointed at

**Status:** open (out of scope for the fix pass)

**File:** `backend/app/repositories/room.py:63`, `scripts/explain_plans.py:274-281`
**Issue:** (a) The owned-rooms list shown in the delete dialog comes back in heap order; it can reorder between opens, and the test works around it by sorting. (b) `reset_dead_tuples` takes an ACCESS EXCLUSIVE lock and rewrites `users`, `messages`, `attachments` and more on the configured `DATABASE_URL`; the only guard is `random_page_cost == 4`, so it will run against a live dev database that holds real data.
**Fix:** (a) `.order_by(Room.name, Room.chat_id)`. (b) Refuse unless a dedicated database name (for example ending in `_plans`) is configured, or document that the script needs a throwaway database.

### IN-05: The new refund branch in `check_current_password` has no test, and a pending load shows no indicator

**Status:** open (new, iteration 2)
**File:** `backend/app/services/user.py:36-40`, `frontend/src/pages/ProfilePage.tsx:125`
**Issue:** (a) The `except HTTPException: limiter.refund(key)` path (hash queue busy, 503) is not covered; removing it would not fail any test, so a busy server would silently burn the user's attempts (K020). (b) With default retries (3, exponential backoff, about 7 s), a failing owned-rooms load keeps confirm disabled with no text until the final failure, so the user sees a dead button without a reason.
**Fix:** (a) Monkeypatch `verify_password` to raise `HTTPException(503)` and assert `f"password|{user.id}"` is absent from `password_check_limiter.stamps`. (b) Render "Loading your rooms..." while `ownedRooms.isPending`.

---

_Reviewed: 2026-11-29T10:30:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
