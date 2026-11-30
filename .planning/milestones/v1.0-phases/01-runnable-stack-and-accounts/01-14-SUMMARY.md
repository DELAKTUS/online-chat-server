---
phase: 01-runnable-stack-and-accounts
plan: 14
subsystem: auth
tags: [fastapi, sessions, cookies, sqlalchemy]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: sessions table, UserSession model, login cookie (plan 04)
provides:
  - current_session and current_user dependencies for every protected route
  - GET /api/v1/users/me
  - POST /api/v1/auth/logout removing only the current session row
  - SessionService.resolve / logout
  - conftest fixture signed_in_client
affects: [phase-01-sessions, phase-01-profile, phase-02-websocket]

actuals:
  tokens: 6500
  tasks: 1
  commits: 3
plan_head_before: 084a06b5dbc6e2b85b07a320cd286e6ff075bc0b
plan_head_after: 0ea1fc14222a55a2c937863ba2620110a2a4e2f1

tech-stack:
  added: []
  patterns:
    - "current_session resolves the cookie; current_user depends on it, FastAPI caches it per request"
    - "session lookup filters expires_at > now() and eager-loads the user in one query"

key-files:
  created:
    - backend/app/services/session.py
    - backend/app/api/dependencies.py
    - backend/app/api/v1/endpoints/users.py
    - backend/tests/test_api/test_users.py
    - backend/tests/test_services/__init__.py
    - backend/tests/test_services/test_session.py
  modified:
    - backend/app/repositories/user_session.py
    - backend/app/api/v1/endpoints/auth.py
    - backend/app/api/v1/api.py
    - backend/tests/conftest.py
    - backend/tests/test_api/test_auth.py

key-decisions:
  - "Resolving a session never writes: no activity time, no sliding expiry (D-05)"
  - "Logout deletes the current row only and clears the cookie (D-06)"

requirements-completed: [AUTH-06, SESS-03]

coverage:
  - id: D1
    description: "GET /users/me returns the signed-in user and 401 without a cookie, with an unknown token, or for a row expiring now or earlier"
    requirement: SESS-03
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_me_with_expired_session_is_refused"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_me_returns_the_signed_in_user"
        status: pass
    human_judgment: false
  - id: D2
    description: "Logout removes only the current session; another browser's session stays valid"
    requirement: AUTH-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_logout_ends_only_the_current_session"
        status: pass
    human_judgment: false
  - id: D3
    description: "Serving GET /users/me runs no INSERT, UPDATE or DELETE and leaves expires_at unchanged"
    requirement: SESS-03
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_session.py#test_resolving_a_session_writes_nothing"
        status: pass
    human_judgment: false

duration: 2 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 14: Current User and Logout Summary

**Cookie-to-user resolution through a strict `expires_at > now()` session lookup, GET /users/me, and single-session logout, with a statement-level proof that reads never write**

## Performance

- **Duration:** 2 min
- **Tasks:** 1
- **Files modified:** 11

## Accomplishments
- `current_user` dependency (via `current_session`) ready for every later protected route
- `GET /api/v1/users/me` returns the user; 401 "Not authenticated" for missing, unknown, expired and exactly-now sessions
- `POST /api/v1/auth/logout` returns 204, deletes one row, clears the cookie; a second browser session stays valid
- `before_cursor_execute` test proves no INSERT/UPDATE/DELETE while serving a signed-in request

## Task Commits

1. **Task 1: current_user, GET /users/me, logout, no writes on read**
   - `21637aa` test (RED: /users/me returned 404)
   - `f53728a` feat
   - `0ea1fc1` test (drop unneeded listener teardown to meet the plan's single-mention criterion)

K020 mutation: changing `>` to `>=` in the repository made `test_me_with_expired_session_is_refused[exactly-now]` fail with 200 != 401; restored.

## Files Created/Modified
- `backend/app/repositories/user_session.py` - get_active_by_token_hash with joinedload of the user
- `backend/app/services/session.py` - SessionService.resolve / logout
- `backend/app/api/dependencies.py` - current_session, current_user
- `backend/app/api/v1/endpoints/users.py` - GET /me
- `backend/app/api/v1/endpoints/auth.py` - logout route
- `backend/app/api/v1/api.py` - users router registration
- `backend/tests/` - signed_in_client fixture, users, auth and no-write tests

## Decisions Made
None - followed plan as specified.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Known Stubs
None

## Threat Flags
None

## Next Phase Readiness
Later plans depend on `current_user` and reuse `signed_in_client` unchanged.

## Verification
- `pytest -q` 74 passed; ruff check, ruff format --check and mypy app clean
- Acceptance greps: current_user 1, joinedload 1, before_cursor_execute 1, prefix="/users" 1

## Self-Check: PASSED
All created files exist; commits 21637aa, f53728a, 0ea1fc1 are on the branch.
