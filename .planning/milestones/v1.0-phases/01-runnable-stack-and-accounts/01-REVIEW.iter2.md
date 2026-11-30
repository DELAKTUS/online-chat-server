---
phase: 01-runnable-stack-and-accounts
reviewed: 2026-11-27T14:10:00Z
depth: standard
files_reviewed: 103
files_reviewed_list:
  - .gitattributes
  - .gitignore
  - backend/.dockerignore
  - backend/.python-version
  - backend/Dockerfile
  - backend/alembic.ini
  - backend/app/__init__.py
  - backend/app/api/__init__.py
  - backend/app/api/dependencies.py
  - backend/app/api/v1/__init__.py
  - backend/app/api/v1/api.py
  - backend/app/api/v1/endpoints/__init__.py
  - backend/app/api/v1/endpoints/auth.py
  - backend/app/api/v1/endpoints/sessions.py
  - backend/app/api/v1/endpoints/users.py
  - backend/app/core/__init__.py
  - backend/app/core/config.py
  - backend/app/core/lifespan.py
  - backend/app/core/rate_limit.py
  - backend/app/core/security.py
  - backend/app/db/__init__.py
  - backend/app/db/base.py
  - backend/app/main.py
  - backend/app/models/__init__.py
  - backend/app/models/models.py
  - backend/app/models/password_reset.py
  - backend/app/models/user.py
  - backend/app/models/user_session.py
  - backend/app/repositories/__init__.py
  - backend/app/repositories/base.py
  - backend/app/repositories/password_reset.py
  - backend/app/repositories/user.py
  - backend/app/repositories/user_session.py
  - backend/app/schemas/__init__.py
  - backend/app/schemas/auth.py
  - backend/app/schemas/pagination.py
  - backend/app/schemas/session.py
  - backend/app/schemas/user.py
  - backend/app/services/__init__.py
  - backend/app/services/auth.py
  - backend/app/services/mail_client.py
  - backend/app/services/session.py
  - backend/app/services/user.py
  - backend/migrations/env.py
  - backend/migrations/script.py.mako
  - backend/migrations/versions/0001_create_users.py
  - backend/migrations/versions/0002_create_sessions.py
  - backend/migrations/versions/0003_create_password_resets.py
  - backend/pyproject.toml
  - backend/tests/__init__.py
  - backend/tests/conftest.py
  - backend/tests/test_api/__init__.py
  - backend/tests/test_api/test_auth.py
  - backend/tests/test_api/test_password_reset.py
  - backend/tests/test_api/test_sessions.py
  - backend/tests/test_api/test_users.py
  - backend/tests/test_core/__init__.py
  - backend/tests/test_core/test_rate_limit.py
  - backend/tests/test_migrations.py
  - backend/tests/test_repositories/__init__.py
  - backend/tests/test_repositories/test_password_reset.py
  - backend/tests/test_repositories/test_user.py
  - backend/tests/test_schemas/__init__.py
  - backend/tests/test_schemas/test_user.py
  - backend/tests/test_services/__init__.py
  - backend/tests/test_services/test_mail_client.py
  - backend/tests/test_services/test_session.py
  - docker-compose.yml
  - frontend/.dockerignore
  - frontend/Dockerfile
  - frontend/biome.json
  - frontend/index.html
  - frontend/nginx.conf
  - frontend/package.json
  - frontend/src/App.test.tsx
  - frontend/src/App.tsx
  - frontend/src/api/client.ts
  - frontend/src/api/errors.ts
  - frontend/src/api/schema.d.ts
  - frontend/src/auth/useLogin.ts
  - frontend/src/auth/useMe.ts
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/GuestLayout.tsx
  - frontend/src/index.css
  - frontend/src/main.tsx
  - frontend/src/pages/ChangePasswordPage.test.tsx
  - frontend/src/pages/ChangePasswordPage.tsx
  - frontend/src/pages/ForgotPasswordPage.test.tsx
  - frontend/src/pages/ForgotPasswordPage.tsx
  - frontend/src/pages/HomePage.tsx
  - frontend/src/pages/LoginPage.test.tsx
  - frontend/src/pages/LoginPage.tsx
  - frontend/src/pages/RegisterPage.test.tsx
  - frontend/src/pages/RegisterPage.tsx
  - frontend/src/pages/ResetPasswordPage.test.tsx
  - frontend/src/pages/ResetPasswordPage.tsx
  - frontend/src/pages/SessionsPage.test.tsx
  - frontend/src/pages/SessionsPage.tsx
  - frontend/src/test-setup.ts
  - frontend/src/test-utils.tsx
  - frontend/tsconfig.json
  - frontend/vite.config.ts
  - scripts/smoke.py
findings:
  critical: 1
  warning: 7
  info: 7
  total: 15
  necessity: 1
status: issues_found
---

# Phase 1: Code Review Report

**Reviewed:** 2026-11-27T14:10:00Z
**Depth:** standard
**Files Reviewed:** 103
**Status:** issues_found

## Summary

Reviewed the full Phase 1 scope (backend, migrations, compose and nginx, frontend, smoke script). `ruff check`, `ruff format --check` and `mypy app` pass; the Docker-backed test suite was not run. Locked decisions D-01 to D-10 are implemented as specified except where noted. Layering follows the FastAPI rule file. One defect is certain to break a locked decision in Phase 10 (reserved `admin` username re-validated on every response). The remaining findings are unauthenticated argon2 amplification, a rate limiter whose memory cap does not hold, cross-user stale client cache, session-row growth, a config-rule violation, and hygiene items. No structural findings (fallow) were provided. Necessity rubric was read and applied.

## Critical Issues

### CR-01: Read schema re-runs the reserved-username check, so the Phase 10 `admin` account cannot be returned by any endpoint

**File:** `backend/app/schemas/user.py:57-70,81-87`
**Issue:** `User` (the response model for `/auth/register`, `/auth/login`, `/users/me`) inherits `UserBase`, whose `_validate_username` rejects `RESERVED_USERNAMES`. FastAPI validates the returned ORM object against the response model, so the validator runs on output. D-10 says `admin` stays free for the site admin that Phase 10 creates from env vars. Once that row exists, `GET /users/me` and `POST /auth/login` for it raise `ResponseValidationError` (HTTP 500). Verified: `User.model_validate(<obj with username="admin">, from_attributes=True)` raises `username_reserved`. The same applies to the email validator on output: any stored email that fails `_normalize_email` 500s instead of rendering. No test covers a reserved name on the read path.
**Fix:** Keep input rules on the input schemas only. Make `UserBase` plain fields and put the validators on `UserCreate`:
```python
class UserBase(BaseModel):
    email: str
    username: str

class UserCreate(UserBase):
    email: Email
    username: Annotated[str, AfterValidator(_validate_username)]
    password: Password
```
Add a test that serializes a user named `admin` through `/users/me`.

## Warnings

### WR-01: Unauthenticated requests trigger a 64 MiB argon2 hash each, with no limit on register or reset-confirm

**File:** `backend/app/services/auth.py:46,148-150`, `backend/app/core/security.py:10-16`
**Issue:** `register` hashes before anything else, and `confirm_password_reset` hashes the new password before it checks the token. Neither endpoint is rate limited. `login` is limited per `ip|email`, and an attacker varies the email, so it is effectively open too (unknown emails hash `DUMMY_HASH`). `PasswordHash.recommended()` uses argon2-cffi defaults (about 64 MiB, 3 passes); `asyncio.to_thread` runs up to about 32 at once, so a few hundred requests pin CPU and allocate GBs. The hash-before-token ordering buys nothing: the token is 256-bit random and stored as SHA-256, so there is no timing oracle to hide, and the unit of work is not committed until the end, so consuming first cannot lose a token on a hash failure.
**Fix:** In `confirm_password_reset`, call `consume` first, return 404 if it yields no user, then hash. Add an IP-keyed limiter (reuse `RateLimiter`) for register and reset-confirm, and bound concurrent hashes with an `asyncio.Semaphore` inside `hash_password`/`verify_password`.

### WR-02: RateLimiter cap does not bound memory, and the sweep runs O(n) on every request once it is passed

**File:** `backend/app/core/rate_limit.py:12,34-40`
**Issue:** Past `MAX_KEYS` the sweep drops only keys whose newest stamp is older than the window. A flood of distinct keys inside one window (the reset limiter key is the attacker-chosen email; the login key includes the attacker-chosen email) is not evicted, so `stamps` still grows without bound, and every later `record` rebuilds the whole dict. The comment claims the sweep prevents unbounded growth; it does not. The reset limiter also has no IP dimension, so one client can burn the 3-per-15-min budget of any victim email (locking the victim out of reset), and spray unlimited emails.
**Fix:** Enforce a hard cap (reject or drop the oldest key with `next(iter(self.stamps))` when full) and sweep only when the cap is hit, not every call. Key the reset limiter on `ip|email` as login does, or add a second per-IP limiter.

### WR-03: Query cache survives sign-out and sign-in, so the next user in the same tab sees the previous user's sessions

**File:** `frontend/src/components/AppLayout.tsx:11-14`, `frontend/src/auth/useLogin.ts:15-18`
**Issue:** Sign out only does `setQueryData(["me"], null)`. The `["sessions"]` entry stays in the cache (default `gcTime` 5 minutes, `staleTime` 0). If another account signs in in the same SPA instance and opens `/sessions`, React Query renders the cached previous-user rows (browser, IP, times) until the refetch returns.
**Fix:** `queryClient.clear()` on sign-out success (then `setQueryData(["me"], null)`), and `queryClient.clear()` before `setQueryData(["me"], user)` in `useLogin.onSuccess`.

### WR-04: Register succeeds but the follow-up login failure is reported as a register failure, and a retry shows a misleading 409

**File:** `frontend/src/pages/RegisterPage.tsx:17-24`
**Issue:** The register mutation awaits `login.mutateAsync` inside its own `mutationFn`. If the account is created but login fails (429 from the limiter, network drop, 5xx), the page shows the login error under a register form with the data still filled in. Clicking "Create account" again returns "Email already registered" although the user just created it. There is no path telling the user to sign in.
**Fix:** After a successful POST register, on login failure navigate to `/login` (optionally with a notice) instead of surfacing the error on the register form; or run login in the `onSuccess` of the register mutation and handle its failure separately.

### WR-05: Session rows are never purged and the Sessions list silently truncates at 100

**File:** `backend/app/core/lifespan.py:8-10`, `backend/app/services/auth.py:102-112`, `frontend/src/pages/SessionsPage.tsx:9-11`
**Issue:** Every successful login inserts a row; rows leave only on logout of that exact session or a password reset. Expired rows (24 h and 30 d lifetimes) stay forever, `lifespan` is an empty stub, and there is no per-user cap, so a script looping valid logins grows the table unbounded. The UI requests `limit: 100` once and has no paging control, so a user with more than 100 active sessions cannot see the rest (SESS-01 says "list of active sessions"), even though the API returns `pages`/`total`.
**Fix:** Delete expired rows for the user inside `login` (`DELETE ... WHERE user_id = :id AND expires_at <= now()`, one statement in the same transaction) and optionally cap active sessions per user. Show total/paging in `SessionsPage` or render a "showing 100 of N" line.

### WR-06: Mailpit inbox link is derived from a string compare against a literal host name

**File:** `backend/app/services/auth.py:94-96`
**Issue:** `inbox_url="/mailpit/" if settings.SMTP_HOST == "mailpit" else None` hard-codes both a path and a service name in code. The rule file (Config) says every host and path is a setting. Anyone who runs the bundled catcher under another alias, or points `SMTP_HOST` at a real relay that happens to resolve the same, gets the wrong answer; the `/mailpit/` nginx location and the `MP_WEBROOT` in compose are a second, unlinked copy of the same literal.
**Fix:** Add `MAIL_INBOX_URL: str | None = "/mailpit/"` to `Settings`, set it to empty in the real-SMTP case via the compose env (`env_ignore_empty` already maps empty to the default, so use an explicit `MAIL_INBOX_ENABLED: bool` or default None and set it in compose), and return `settings.MAIL_INBOX_URL`.

### WR-07: Reset request leaks account existence through response time

**File:** `backend/app/services/auth.py:98-113`
**Issue:** The response body is identical for known and unknown emails, but the known path does a DELETE, an INSERT and a COMMIT (plus scheduling mail) while the unknown path returns right after one SELECT. The difference is several round trips and measurable, which defeats the deliberate "same answer" design (AUTH-12 research recommendation). Registration already reveals existence via 409, which is a product decision; the reset endpoint is built to avoid it.
**Fix:** Do the token write and commit in the background task as well (open `SessionLocal()` there per the rule file), so both branches only perform the lookup before returning; or accept and document the oracle given the 409 on register.

## Info

### IN-01: Empty lifespan is a no-op hook

**File:** `backend/app/core/lifespan.py:8-10`, `backend/app/main.py:5,10`
**Category:** necessity
**Issue:** `lifespan` yields with no startup or shutdown work and is wired into `FastAPI(...)`. FastAPI needs no lifespan to run (`main.py` and the repo contain no startup task, and nothing registers one). It exists for a Phase 2+ hub; K006 forbids speculative scaffolding. This rests on judgment about future phases, so Info.
**Fix:** Delete the module and the argument; add it in the phase that has work for it (it can also host the expired-session purge from WR-05).

### IN-02: Unused generic repository methods

**File:** `backend/app/repositories/base.py:18-30`
**Issue:** `get_multi` and `count` have no caller in `app/` or the tests (grep). `update` also silently skips keys that are not columns (`if field in column_names`), so a typo in a service call such as `{"password_hsh": ...}` is dropped without error and the password is not changed.
**Fix:** Remove `get_multi`/`count` until a caller exists; make `update` raise on unknown keys (or drop the filter and let `setattr` on a typed model be checked by mypy via a typed update schema).

### IN-03: Module docstring in rate_limit.py

**File:** `backend/app/core/rate_limit.py:1`
**Issue:** User rule K016 allows docstrings only for migrations. The class name already says it.
**Fix:** Delete line 1.

### IN-04: Cookie lifetime and session expiry are computed in two places

**File:** `backend/app/api/v1/endpoints/auth.py:40`, `backend/app/services/auth.py:98-102`
**Issue:** The endpoint computes `SESSION_REMEMBER_DAYS * 86400` for `max_age` while the service computes the matching `timedelta` for `expires_at`. They agree today (tests cover both) but can drift.
**Fix:** Have `login` return the lifetime (or the `expires_at`) it used, or return the `UserSession` and derive `max_age` from it.

### IN-05: Container and edge hardening gaps

**File:** `backend/Dockerfile:1-8`, `frontend/nginx.conf:1-23`, `docker-compose.yml:15-17`
**Issue:** The backend image runs uvicorn as root. nginx sends no `X-Content-Type-Options`, `X-Frame-Options`/`frame-ancestors` or `Referrer-Policy`, so the sign-in page can be framed (clickjacking) and the reset page can leak. `/mailpit/` is proxied unconditionally, so with real SMTP configured an empty, unauthenticated catcher UI is still public; with the default config anyone who can reach port 8080 can read every reset link by design (D-DEPL-03), which is worth one line in the Phase 8 README.
**Fix:** `RUN useradd -r app` plus `USER app` in the Dockerfile; add `add_header X-Content-Type-Options nosniff always; add_header X-Frame-Options DENY always;` in nginx; gate the mailpit service behind a compose profile or document it.

### IN-06: Duplicated form markup, magic number 8, and missing autocomplete hints

**File:** `frontend/src/pages/ChangePasswordPage.tsx:28-32`, `RegisterPage.tsx:31-37`, `ResetPasswordPage.tsx:33-39`; `frontend/src/components/AppLayout.tsx`, `GuestLayout.tsx`
**Issue:** The password length rule and mismatch check are copied into three pages (`password.length < 8`), the input class string appears about 12 times, and the header block is duplicated across the two layouts (K010). Password inputs have no `autoComplete` (`current-password` / `new-password`), so password managers mis-handle register, change and reset forms.
**Fix:** One `validatePasswordPair(password, confirm)` helper and a `PasswordField` component; add `autoComplete` attributes.

### IN-07: Sign-out failure is silent and change-password has no throttle

**File:** `frontend/src/components/AppLayout.tsx:7-14`, `backend/app/services/user.py:12-17`
**Issue:** A failed logout request leaves the button re-enabled with no message (network error), so the user believes they are still safely signed in or out. `change_password` verifies the current password without any limiter, so a hijacked session can brute-force the current password at argon2 speed (bounded only by WR-01).
**Fix:** Render `signOut.isError` text; reuse `RateLimiter` keyed on user id for `change_password`.

---

_Reviewed: 2026-11-27T14:10:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
