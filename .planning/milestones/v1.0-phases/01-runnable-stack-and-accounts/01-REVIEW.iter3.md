---
phase: 01-runnable-stack-and-accounts
reviewed: 2026-11-27T14:30:00Z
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
  warning: 2
  info: 8
  total: 10
  necessity: 1
status: issues_found
---

# Phase 1: Code Review Report

**Reviewed:** 2026-11-27T14:30:00Z
**Depth:** standard
**Files Reviewed:** 103
**Status:** issues_found

## Summary

Re-review after fix commits 39f02b1..97a4df4 (CR-01, WR-01 to WR-07). Each claimed fix was checked against the current code. CR-01 (read schema no longer validates reserved names), WR-03 (cache drop on sign-in and sign-out), WR-04 (register then login failure goes to /login?registered=1), WR-05 (expired sessions purged on login, truncation notice), WR-06 (inbox URL setting) and WR-07 (token written in a background task, both branches answer after one lookup) hold and introduced no defect I could prove. WR-01 and WR-02 from the previous review are only partly closed: the memory problem is bounded, but the limiters can still be flushed or sidestepped, and login still has no per-IP bound. Seven Info items from the previous review were out of fix scope and still stand against the current code. Tests were not run (Docker-backed); the checks were by reading. No structural findings (fallow) were provided. Necessity rubric not re-read; IN-01 carries over unchanged.

## Warnings

### WR-01: Reset-request limiter can be flushed and has no per-IP cap

**File:** `backend/app/core/rate_limit.py:33-37`, `backend/app/services/auth.py:104`
**Issue:** The key is `ip|email` and the email is attacker-chosen. `record` evicts `next(iter(self.stamps))`, the oldest-inserted key, even when that key is the one currently rate limited. A client sends 3 reset requests for a victim email, then 10,000 requests with distinct unknown emails (each costs one SELECT, no hashing, no mail), which evicts the victim key, and repeats. The 3-per-15-minute budget is then not a budget. Separately, one IP can trigger a reset mail to every distinct known address with no cap, using the SMTP relay as an unthrottled sender.
**Fix:** Add a per-IP limiter on reset-request next to the `ip|email` one (reuse `anonymous_limiter` with key `reset-request|{ip}`), and when evicting at `MAX_KEYS` prefer the key with the oldest newest stamp, or reject new keys while full.

### WR-02: Login is not bounded per IP, so unauthenticated traffic can starve every password hash behind the shared semaphore

**File:** `backend/app/services/auth.py:75-85`, `backend/app/core/security.py:9-18`
**Issue:** `login` is limited per `ip|email` only. An attacker varies the email, and every request (unknown emails verify `DUMMY_HASH`) takes a slot in `hash_slots` (4). The waiter queue is unbounded and FIFO, and register, login and change-password share it, so a few hundred requests per second keep legitimate sign-ins waiting indefinitely. The semaphore fixed memory exhaustion but moved the problem to availability.
**Fix:** Count every login attempt against a per-IP limiter (separate key, higher limit than the register one), and reject with 503 when more than N callers are waiting on `hash_slots`.

## Info

### IN-01: Empty lifespan is a no-op hook

**File:** `backend/app/core/lifespan.py:8-10`, `backend/app/main.py:5,10`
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

**File:** `backend/app/api/v1/endpoints/auth.py:40`, `backend/app/services/auth.py:98-102`
**Issue:** The endpoint computes `SESSION_REMEMBER_DAYS * 86400` for `max_age`; the service computes the matching `timedelta` for `expires_at`. They agree today and can drift.
**Fix:** Have `login` return the lifetime it used and derive `max_age` from it.

### IN-05: Container and edge hardening gaps

**File:** `backend/Dockerfile:1-8`, `frontend/nginx.conf:1-23`, `docker-compose.yml:15-17`
**Issue:** The backend image runs uvicorn as root. nginx sets no `X-Content-Type-Options`, `X-Frame-Options` or `Referrer-Policy`, so the sign-in page can be framed. `/mailpit/` is proxied unconditionally, so every reset link is readable by anyone who can reach the port (by design for the demo; worth a README line), and the catcher UI stays public when real SMTP is set.
**Fix:** `USER` a non-root account in the Dockerfile; add `add_header X-Content-Type-Options nosniff always;` and `add_header X-Frame-Options DENY always;`; put mailpit behind a compose profile or document it.

### IN-06: Duplicated form markup, magic number 8, missing autocomplete hints

**File:** `frontend/src/pages/ChangePasswordPage.tsx`, `RegisterPage.tsx:34-36`, `ResetPasswordPage.tsx`; `frontend/src/components/AppLayout.tsx`, `GuestLayout.tsx`
**Issue:** The password length and mismatch check is copied into three pages, the input class string repeats about 12 times, the header block is duplicated across the layouts (K010), and no password input has `autoComplete` (grep finds none), so password managers mis-handle register, change and reset.
**Fix:** One `validatePasswordPair` helper, a `PasswordField` component, and `autoComplete="current-password"` / `"new-password"`.

### IN-07: Sign-out failure is silent and change-password has no throttle

**File:** `frontend/src/components/AppLayout.tsx:9-16`, `backend/app/services/user.py:12-17`
**Issue:** A failed logout (network error, or a 401 for an already expired session) leaves the user on the page with no message and no way out except a reload. `change_password` verifies the current password with no limiter, so a hijacked session can guess the current password, bounded only by WR-02.
**Fix:** Render `signOut.isError`, and treat a 401 on logout as success; key a `RateLimiter` on the user id for `change_password`.

### IN-08: Register limit counts successful sign-ups and cannot be raised from compose

**File:** `backend/app/services/auth.py:51`, `docker-compose.yml:21-30`
**Issue:** `enforce_limit` records every register call, so the 21st account created from one IP in 15 minutes gets 429. Behind the compose stack all reviewers and scripts share one source address, and the backend `environment:` list passes none of the limit settings, so the only way to raise it is to edit the compose file. A reviewer or e2e script that creates many users to test rooms will hit it. Judgment call on the limit value, so Info.
**Fix:** Pass `ANONYMOUS_WRITE_LIMIT` through compose with the current default, or count only failed attempts.

---

_Reviewed: 2026-11-27T14:30:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
