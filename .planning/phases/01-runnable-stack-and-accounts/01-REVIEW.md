---
phase: 01-runnable-stack-and-accounts
reviewed: 2026-11-27T14:45:00Z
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
  critical: 0
  warning: 1
  info: 10
  total: 11
  necessity: 1
status: issues_found
---

# Phase 1: Code Review Report

**Reviewed:** 2026-11-27T14:45:00Z
**Depth:** standard
**Files Reviewed:** 103
**Status:** issues_found

## Summary

Re-review after fix commits b31c489 (WR-01) and a2d46a5 (WR-02). Both claimed fixes hold. The reset-request path now charges `reset-request|{ip}` on `anonymous_limiter` before the `ip|email` key, so one IP is capped at 20 requests per 15 minutes and cannot mint 10,000 keys to flush a blocked one. nginx overwrites `X-Forwarded-For` with `$remote_addr` (not append), so the client IP cannot be spoofed past uvicorn's `--forwarded-allow-ips='*'`; the smoke script asserts this. Sign-in is now bounded per IP (`login_ip_limiter`) and `run_in_slot` refuses with 503 once 64 callers wait; the counter is balanced by the `finally`, and the 503 paths leave the reset token and the registration unconsumed (the session rolls back). The fix introduced one defect (WR-01 below). Eight Info items from the previous review still hold against the current code (IN-01 to IN-08, IN-07 narrowed because the 401 interceptor in `client.ts` already redirects an expired-session logout); two small new Info items were added. Tests were not run (Docker-backed); checks were by reading. No structural findings (fallow) were provided. The necessity rubric was not re-read; IN-01 carries over unchanged.

## Warnings

### WR-01: Sign-in attempts refused with 503 count as failed passwords

**File:** `backend/app/services/auth.py:91-99`, `backend/app/core/security.py:19-24`
**Issue:** `login` records the attempt on `login_limiter` (line 92, `ip|email`) and on `login_ip_limiter` before it verifies the password, and only a success calls `clear`. When `verify_password` raises the new 503 (queue full), the attempt has already been charged as a failure. Five 503s in a row for the same IP and email (a user retrying during a busy spell, or an attacker holding the queue full from elsewhere while the victim retries) lock that user out for 5 minutes with 429, although no wrong password was ever sent.
**Fix:** Refuse before charging. Check the queue first (or catch the 503 in `login` and roll the stamp back), e.g. in `RateLimiter` add `refund(key)` that pops the last stamp and call it for both limiters when `verify_password` raises `HTTPException`; or move the `queued` check ahead of `enforce_limit`.

## Info

### IN-01: Empty lifespan is a no-op hook

**File:** `backend/app/core/lifespan.py:7-9`, `backend/app/main.py:5,10`
**Category:** necessity
**Issue:** `lifespan` yields with no work and nothing registers a startup or shutdown task; FastAPI runs without it. It is scaffolding for a later phase (K006). Rests on judgment, so Info.
**Fix:** Delete the module and the `lifespan=` argument until a phase has work for it.

### IN-02: Unused generic repository methods and a silent filter in update

**File:** `backend/app/repositories/base.py:18-30,48-52`
**Issue:** `get_multi` and `count` have no caller in `app/` or `tests/` (grep). `update` skips keys that are not columns, so a typo such as `{"password_hsh": ...}` is dropped and the password silently does not change.
**Fix:** Remove `get_multi`/`count` until used; make `update` raise on unknown keys.

### IN-03: Module docstring in rate_limit.py

**File:** `backend/app/core/rate_limit.py:1`
**Issue:** K016 allows docstrings only on migrations; the class name already says it.
**Fix:** Delete line 1.

### IN-04: Cookie lifetime and session expiry computed in two places

**File:** `backend/app/api/v1/endpoints/auth.py:48`, `backend/app/services/auth.py:108-112`
**Issue:** The endpoint computes `SESSION_REMEMBER_DAYS * 86400` for `max_age`; the service computes the matching `timedelta` for `expires_at`. They agree today and can drift.
**Fix:** Have `login` return the lifetime it used and derive `max_age` from it.

### IN-05: Container and edge hardening gaps

**File:** `backend/Dockerfile:1-8`, `frontend/nginx.conf:1-23`, `docker-compose.yml:16-19`
**Issue:** The backend image runs uvicorn as root. nginx sets no `X-Content-Type-Options`, `X-Frame-Options` or `Referrer-Policy`, so the sign-in page can be framed. `/mailpit/` is proxied unconditionally, so every reset link is readable by anyone who can reach the port (by design for the demo; worth a README line), and the catcher UI stays public when real SMTP is set.
**Fix:** `USER` a non-root account in the Dockerfile; add `add_header X-Content-Type-Options nosniff always;` and `add_header X-Frame-Options DENY always;`; put mailpit behind a compose profile or document it.

### IN-06: Duplicated form markup, magic number 8, missing autocomplete hints

**File:** `frontend/src/pages/ChangePasswordPage.tsx:28-33`, `RegisterPage.tsx:33-39`, `ResetPasswordPage.tsx:31-36`; `frontend/src/components/AppLayout.tsx:23-32`, `GuestLayout.tsx:6-12`
**Issue:** The password length and mismatch check is copied into three pages, the input class string repeats about 12 times, the header block is duplicated across the layouts (K010), and no password input has `autoComplete` (grep finds none), so password managers mis-handle register, change and reset.
**Fix:** One `validatePasswordPair` helper, a `PasswordField` component, and `autoComplete="current-password"` / `"new-password"`.

### IN-07: Sign-out failure is silent and change-password has no throttle

**File:** `frontend/src/components/AppLayout.tsx:9-19`, `backend/app/services/user.py:11-18`
**Issue:** A network failure or 5xx on logout leaves the user on the page with no message (a 401 is already handled by the redirect in `client.ts`). `change_password` verifies the current password with no limiter, so a hijacked session can guess the current password; the new per-IP login cap does not cover this endpoint, only the hash queue bounds it.
**Fix:** Render `signOut.isError`; key a `RateLimiter` on the user id for `change_password`.

### IN-08: Rate-limit defaults count successes, are shared by every client behind the proxy, and cannot be set from compose

**File:** `backend/app/services/auth.py:64,91`, `docker-compose.yml:24-33`, `scripts/smoke.py:66-213`
**Issue:** `enforce_limit` records every register and login call. Behind nginx on Docker Desktop all clients share one source address, so 20 sign-ups or 100 sign-ins per 15 minutes cap the whole stack. A reviewer or e2e script that creates many users hits 429, and the backend `environment:` list passes none of `ANONYMOUS_WRITE_LIMIT`, `LOGIN_IP_LIMIT`, `RESET_REQUEST_LIMIT` or `LOGIN_FAILURE_LIMIT`, so raising them means editing compose. `smoke.py` itself spends 6 register and 5 reset-request slots per run, so a fifth run inside 15 minutes fails on 429. Judgment call on the values, so Info.
**Fix:** Pass the limit settings through compose with the current defaults, and make `smoke.py` tolerate 429 or note the cool-down.

### IN-09: HTTPException raised from core/security.py

**File:** `backend/app/core/security.py:19-24`
**Issue:** The architecture rules put `HTTPException` in services; `run_in_slot` raises it from a core helper, so every caller of `hash_password`/`verify_password` inherits an HTTP concern, and the next non-HTTP caller (worker, CLI) gets an HTTP exception.
**Fix:** Raise a domain `PasswordWorkBusy` in `security.py` and map it to 503 once, in an exception handler registered in `main.py`.

### IN-10: Always-true assertion in schema test

**File:** `backend/tests/test_schemas/test_user.py:45`
**Issue:** `assert app.schemas.user.Email` is truthy for any object; it only exists to use the import and cannot fail when the behaviour breaks (K020).
**Fix:** Delete line 45 and the `import app.schemas.user` on line 6.

---

_Reviewed: 2026-11-27T14:45:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
