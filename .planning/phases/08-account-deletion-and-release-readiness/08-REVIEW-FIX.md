---
phase: 08-account-deletion-and-release-readiness
fixed_at: 2026-11-29T10:15:48.042Z
review_path: /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/08-account-deletion-and-release-readiness/08-REVIEW.md
iteration: 2
findings_in_scope: 4
fixed: 4
skipped: 0
status: all_fixed
---

# Phase 8: Code Review Fix Report

**Fixed at:** 2026-11-29T10:13:02.555Z
**Source review:** /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/08-account-deletion-and-release-readiness/08-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 3
- Fixed: 3
- Skipped: 0

Info findings (IN-01 to IN-04) are out of scope for `critical_warning` and remain in REVIEW.md.

## Fixed Issues

### WR-01: Account deletion and password change verify the current password with no attempt limit

**Files modified:** `backend/app/services/auth.py`, `backend/app/services/user.py`, `backend/tests/conftest.py`, `backend/tests/test_api/test_users.py`
**Commit:** 94dade7
**Applied fix:** Added `AuthService.password_check_limiter` (same limit and window as `login_limiter`). `UserService.check_current_password` enforces it per user id, refunds on a 503 busy hash queue, clears it on success, and is used by both `delete_account` and `change_password`. Tests: Nth wrong password gives 429 with Retry-After on both endpoints, and a correct password clears the count. The conftest autouse fixture resets the new limiter.

### WR-02: Delete-account dialog lets the user confirm while the owned-rooms warning is loading or has failed

**Files modified:** `frontend/src/pages/ProfilePage.tsx`, `frontend/src/pages/ProfilePage.test.tsx`
**Commit:** 27e157e
**Applied fix:** Confirm is disabled until the `owned-rooms` query succeeds; a load failure shows "Could not load your rooms. Close and try again." Tests: pending and failed load keep the button disabled; the existing dialog tests now wait for it to enable.

### WR-03: `Row[tuple[...]]` return annotations contradict SQLAlchemy 2.1's variadic `Row`

**Files modified:** `backend/app/repositories/room.py`, `backend/app/services/user.py`
**Commit:** eada4ec
**Applied fix:** Annotations changed to `list[Row[int, str, int]]`. Annotation-only, no test (cannot fail at runtime).

## Verification

Gates ran in the isolated worktree, not the main checkout: backend `pytest` on `tests/test_api/test_users.py`, `tests/test_api/test_account_deletion.py`, `tests/test_services/test_account_deletion.py` (52 passed, run before WR-03; test_users re-run after, 25 passed), ruff check and format, mypy `app`; frontend `ProfilePage.test.tsx` (14 passed), biome lint, `npm run build`. Full suites were not run. Branch fast-forwarded cleanly (no rebase needed); worktree, temp branch and sentinel removed.

WR-01 is a logic change; the 429 behavior is test-covered but worth a human glance at the shared limit (5 failures per 300 s per user across both endpoints).


---

# Iteration 2

**Fixed at:** 2026-11-29T10:15:48.042Z
**Source review:** /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/08-account-deletion-and-release-readiness/08-REVIEW.md
**Iteration:** 2

**Summary:**
- Findings in scope: 1 (WR-04; WR-01 to WR-03 fixed in iteration 1)
- Fixed: 1
- Skipped: 0

## Fixed Issues

### WR-04: Confirm re-enables on cached owned-rooms data, so the destruction warning can list stale rooms

**Files modified:** `frontend/src/pages/ProfilePage.tsx`, `frontend/src/pages/ProfilePage.test.tsx`
**Commit:** a878d27
**Applied fix:** Confirm is now also disabled while `ownedRooms.isFetching`, so a reopened dialog cannot be confirmed against the cached list while the background refetch is in flight. Test: open, cancel, reopen with a never-resolving refetch, assert confirm stays disabled. Proven: with the `isFetching` term removed the new test fails (1 failed, 14 passed); with it, 15 passed.

## Verification

Gates ran in an isolated worktree (own `npm ci`), not the main checkout: frontend `ProfilePage.test.tsx` (15 passed), `biome check .` (clean), `npm run build` (tsc + vite build ok; only the pre-existing chunk-size warning). Full suites not run. Branch fast-forwarded cleanly; worktree, temp branch and sentinel removed.

---

_Fixed: 2026-11-29T10:15:48.042Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 2_
