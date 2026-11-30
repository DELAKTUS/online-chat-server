---
phase: 01-runnable-stack-and-accounts
plan: 06
subsystem: auth
tags: [fastapi, sessions, pagination, password-change]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: current_session and current_user dependencies, signed_in_client fixture (plan 14)
provides:
  - GET /api/v1/sessions/ offset list with the current session marked
  - POST /api/v1/users/me/password
  - PaginatedResponse[T] envelope
  - conftest fixture other_client
affects: [phase-01-sessions, phase-01-frontend-settings, phase-02-session-logout]

actuals:
  tokens: 9000
  tasks: 2
  commits: 4
plan_head_before: a6732dc7d366f12794079b6b5f1b86f064f7a99c
plan_head_after: 4e130c51df485cc17bbaa04ef713c9a4233b5732

tech-stack:
  added: []
  patterns:
    - "is_current is set in the endpoint from the resolved session id, so the client gets the mark in the same response"
    - "offset list pages order by created_at desc then id desc so equal timestamps stay stable"

key-files:
  created:
    - backend/app/schemas/pagination.py
    - backend/app/schemas/session.py
    - backend/app/services/user.py
    - backend/app/api/v1/endpoints/sessions.py
    - backend/tests/test_api/test_sessions.py
  modified:
    - backend/app/repositories/user_session.py
    - backend/app/services/session.py
    - backend/app/schemas/user.py
    - backend/app/api/v1/endpoints/users.py
    - backend/app/api/v1/api.py
    - backend/tests/test_api/test_users.py
    - backend/tests/conftest.py

key-decisions:
  - "A wrong current password answers 403, never 401, so the SPA does not treat it as an ended session"
  - "Changing the password leaves every session row alone (AUTH-08, SESS-04)"
  - "One Session read schema covers the family: sessions have no client create or update"

requirements-completed: [SESS-01, AUTH-08, SESS-04]

duration: 3 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 06: Sessions list and change password Summary

**GET /api/v1/sessions/ lists the caller's unexpired sessions (label, IP, times, current marked, newest first) and POST /api/v1/users/me/password changes the password behind an Argon2-verified current password while keeping every session.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-27T12:51:40Z
- **Completed:** 2026-11-27T12:54:00Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- Sessions list scoped by the session's user id, expired and other users' rows excluded, token digest and owner id absent from the schema
- Offset paging via PaginatedResponse with a stable created_at, id descending order
- Password change: 403 on wrong current password, 422 under 8 characters, 204 on success; old password stops signing in, new one works, other browsers stay signed in

## Task Commits

1. **Task 1: Sessions list** - `148b72c` (test), `f1e2f3a` (feat)
2. **Task 2: Change password** - `6bcb6b3` (test), `4e130c5` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `backend/app/schemas/pagination.py` - PaginatedResponse[T]
- `backend/app/schemas/session.py` - Session read schema with is_current
- `backend/app/repositories/user_session.py` - list_active_by_user, count_active_by_user
- `backend/app/services/session.py` - list_for_user
- `backend/app/api/v1/endpoints/sessions.py` - GET /sessions/
- `backend/app/services/user.py` - UserService.change_password
- `backend/app/schemas/user.py` - PasswordChange
- `backend/app/api/v1/endpoints/users.py` - POST /users/me/password
- `backend/tests/conftest.py` - other_client fixture

## Decisions Made
See key-decisions. K020 checks done: dropping the expires_at filter fails the expired-row test; deleting sessions in change_password fails the other-client test; both restored.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added an other_client fixture to conftest**
- **Found during:** Task 1
- **Issue:** Both new test files need a second signed-in client; the plan lists no conftest change, and an inline helper opening the client twice raised RuntimeError
- **Fix:** One shared fixture in tests/conftest.py
- **Files modified:** backend/tests/conftest.py
- **Commit:** 148b72c

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Test-only, avoids duplicating the helper.

## Issues Encountered
None

## Known Stubs
None

## Threat Flags
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Sessions list and password change APIs are ready for the SPA settings screens. SESS-02 (log out a chosen session) stays in Phase 2.

## Verification
- `uv run pytest -q`: 85 passed; ruff check, ruff format --check and mypy app clean

## Self-Check: PASSED
