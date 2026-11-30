---
phase: 01-runnable-stack-and-accounts
fixed_at: 2026-11-27T14:12:57.288Z
review_path: .planning/phases/01-runnable-stack-and-accounts/01-REVIEW.md
iteration: 1
findings_in_scope: 8
fixed: 8
skipped: 0
status: all_fixed
---

# Phase 1: Code Review Fix Report

**Fixed at:** 2026-11-27T14:12:57.288Z
**Source review:** .planning/phases/01-runnable-stack-and-accounts/01-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 8 (CR-01, WR-01 to WR-07)
- Fixed: 8
- Skipped: 0

Fixes were applied and committed in the main checkout on `gsd/phase-01-runnable-stack-and-accounts`, not in a temporary worktree. The orchestrator forbade creating branches, and the frontend gates need the checkout's `node_modules`. Verification ran in the main checkout: after each fix, ruff, ruff format, mypy and the full backend suite (`uv run pytest`, 128 passed at the end); for frontend fixes also biome, vitest (44 passed) and `npm run build`. Info findings (IN-01 to IN-07, including the necessity finding IN-01) are out of scope for `critical_warning` and remain in REVIEW.md.

## Fixed Issues

### CR-01: Read schema re-runs the reserved-username check

**Status:** fixed: requires human verification
**Files modified:** `backend/app/schemas/user.py`, `backend/tests/test_api/test_users.py`
**Commit:** 39f02b1
**Applied fix:** `UserBase` is now plain `email: str`, `username: str`. The email normalizer, the username format check and the reserved-name check live on `UserCreate` only, so D-10 holds on input and a stored `admin` row can be returned. New test `test_me_returns_a_reserved_username` fails with `ResponseValidationError` on the old schema.

### WR-01: Unauthenticated requests trigger an argon2 hash each

**Status:** fixed: requires human verification
**Files modified:** `backend/app/services/auth.py`, `backend/app/core/security.py`, `backend/app/core/config.py`, `backend/app/api/dependencies.py`, `backend/app/api/v1/endpoints/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_api/test_auth.py`, `backend/tests/test_api/test_password_reset.py`, `backend/tests/test_core/test_security.py`
**Commit:** 53e832b
**Applied fix:** `confirm_password_reset` consumes the token first and hashes only for a valid one. A new per-IP `anonymous_limiter` (settings `ANONYMOUS_WRITE_LIMIT` 20, `ANONYMOUS_WRITE_WINDOW_SECONDS` 900) guards register and reset-confirm. `hash_password` and `verify_password` share a semaphore sized by `PASSWORD_HASH_CONCURRENCY` (4). The repeated 429 block became one `enforce_limit` helper used by four call sites, and the `client.host` lookup became a `client_ip` dependency shared by login, register, reset-request and reset-confirm.

### WR-02: RateLimiter cap does not bound memory

**Status:** fixed: requires human verification
**Files modified:** `backend/app/core/rate_limit.py`, `backend/app/services/auth.py`, `backend/app/api/v1/endpoints/auth.py`, `backend/tests/test_core/test_rate_limit.py`, `backend/tests/test_api/test_password_reset.py`
**Commit:** d2a0030
**Applied fix:** Recording a new key at `MAX_KEYS` evicts the oldest key in O(1); the per-call O(n) sweep is gone. The reset limiter is keyed `ip|email`, so one client cannot burn a victim's reset budget from another address.

### WR-03: Query cache survives sign-out and sign-in

**Status:** fixed
**Files modified:** `frontend/src/auth/useMe.ts`, `frontend/src/auth/useLogin.ts`, `frontend/src/components/AppLayout.tsx`, `frontend/src/test-utils.tsx`, `frontend/src/App.test.tsx`, `frontend/src/pages/LoginPage.test.tsx`
**Commit:** 1a1f3a1
**Applied fix:** `dropOtherUsersData` removes every query except `["me"]` on sign-out and on login success. It is used instead of `queryClient.clear()` so the active `["me"]` observers of the route guards are not detached. `renderAt` now returns its QueryClient for the two new tests.

### WR-04: Register succeeds but login failure is reported as register failure

**Status:** fixed: requires human verification
**Files modified:** `frontend/src/pages/RegisterPage.tsx`, `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/RegisterPage.test.tsx`, `frontend/src/pages/LoginPage.test.tsx`
**Commit:** 0d0c184
**Applied fix:** The register mutation only registers. Its `onSuccess` starts the login, and a failed login navigates to `/login?registered=1`, which shows "Account created. Sign in to continue." The button stays disabled during the follow-up login so a double click cannot re-register.

### WR-05: Session rows never purged, list truncates at 100

**Status:** fixed: requires human verification
**Files modified:** `backend/app/repositories/user_session.py`, `backend/app/services/auth.py`, `backend/tests/test_api/test_auth.py`, `frontend/src/pages/SessionsPage.tsx`, `frontend/src/pages/SessionsPage.test.tsx`
**Commit:** 37c8b1d
**Applied fix:** `login` deletes the user's expired session rows in the same transaction. `SessionsPage` shows "Showing N of M sessions" when the list is truncated. The optional per-user cap on active sessions was not added: it needs a product decision on what to evict.

### WR-06: Mailpit inbox link derived from a literal host name

**Status:** fixed
**Files modified:** `backend/app/core/config.py`, `backend/app/services/auth.py`, `backend/tests/test_api/test_password_reset.py`
**Commit:** a08c9ba
**Applied fix:** New setting `MAIL_INBOX_URL` (default `/mailpit/`) and a `bundled_inbox_url` property that returns it only while `SMTP_HOST` still equals the bundled default host, so real SMTP needs no extra env var. The review's `MAIL_INBOX_ENABLED` flag was not used: `env_ignore_empty` and the compose pass-through would force reviewers using real SMTP to set a second variable. The `/mailpit/` nginx location and `MP_WEBROOT` in compose remain a separate infrastructure copy of the same path.

### WR-07: Reset request leaks account existence through response time

**Status:** fixed: requires human verification
**Files modified:** `backend/app/services/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_api/test_password_reset.py`
**Commit:** 97a4df4
**Applied fix:** Both branches now do only the user lookup before answering. For a known email the delete, insert, commit and mail send run in the background task `issue_reset_token`, which opens its own `SessionLocal()` as the rule file requires. The `db` test fixture patches `SessionLocal` in `app.services.auth` to reuse the test session. Trade-off: a database failure in that task is no longer visible to the request and only reaches the server log.

---

_Fixed: 2026-11-27T14:12:57.288Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
