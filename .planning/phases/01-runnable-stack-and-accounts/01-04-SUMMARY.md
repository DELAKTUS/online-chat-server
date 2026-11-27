---
phase: 01-runnable-stack-and-accounts
plan: 04
subsystem: auth
tags: [fastapi, sessions, cookies, argon2, sqlalchemy, alembic]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: users table, register endpoint, hash_password (plan 03)
provides:
  - sessions table (migration 0002) and UserSession model
  - POST /api/v1/auth/login issuing an opaque HttpOnly SameSite=Lax cookie
  - fixed 30-day / 24-hour session lifetimes from settings, DB-clock expiry
  - token_digest, new_token, verify_password, DUMMY_HASH in core/security
  - conftest fixture user
affects: [01-14, phase-02-sessions, phase-02-websocket]

actuals:
  tokens: 14000
  tasks: 1
  commits: 2
plan_head_before: 324db99184c4139e165b6638477d677335dab2db
plan_head_after: bd8e242c455421b0cd354ddb13291893b1086f65

tech-stack:
  added: []
  patterns:
    - "session row stores SHA-256 digest of an opaque token, expires_at = func.now() + lifetime"
    - "login timing equalised by verifying against DUMMY_HASH for unknown emails"

key-files:
  created:
    - backend/app/models/user_session.py
    - backend/migrations/versions/0002_create_sessions.py
    - backend/app/repositories/user_session.py
    - backend/app/schemas/auth.py
  modified:
    - backend/app/models/models.py
    - backend/app/core/config.py
    - backend/app/core/security.py
    - backend/app/repositories/user.py
    - backend/app/services/auth.py
    - backend/app/api/v1/endpoints/auth.py
    - backend/tests/conftest.py
    - backend/tests/test_api/test_auth.py

key-decisions:
  - "Cookie Max-Age and row expires_at both read SESSION_REMEMBER_DAYS so they cannot drift"
  - "Browser label computed inline in AuthService.login (single use), raw User-Agent never stored"

requirements-completed: [AUTH-04, AUTH-05, SESS-03]

coverage:
  - id: D1
    description: "Login sets an HttpOnly SameSite=Lax session cookie; Max-Age 2592000 when kept (default), none otherwise"
    requirement: AUTH-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_login_keep_signed_in_sets_persistent_http_only_cookie"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_login_without_keep_signed_in_sets_session_cookie"
        status: pass
    human_judgment: false
  - id: D2
    description: "Session row expires exactly 30 days (kept) or 24 hours (not kept) after created_at and stores only the token digest, label and IP"
    requirement: SESS-03
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_login_row_expires_30_days_after_creation_when_kept"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_login_row_stores_digest_label_and_ip_not_the_token"
        status: pass
    human_judgment: false
  - id: D3
    description: "Email is case-insensitive; wrong password and unknown email give the same 401"
    requirement: AUTH-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_login_wrong_password_and_unknown_email_look_the_same"
        status: pass
    human_judgment: false

duration: 2 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 04: Sign-in Sessions Summary

**Server-side sign-in: sessions table keyed by SHA-256 of an opaque HttpOnly cookie token, with fixed 30-day or 24-hour DB-clock expiry and one generic 401 for bad credentials**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-27T12:43:00Z
- **Completed:** 2026-11-27T12:45:00Z
- **Tasks:** 1
- **Files modified:** 12

## Accomplishments
- `POST /api/v1/auth/login` verifies credentials with Argon2, mints a 256-bit token and sets the cookie (HttpOnly, SameSite=lax, Max-Age only when keep_signed_in)
- `sessions` table (revision 0002) with unique token digest, indexed user_id cascade FK and no activity-time column (D-05)
- Unknown email burns an Argon2 verify against `DUMMY_HASH`, so timing and message match a wrong password

## Task Commits

1. **Task 1 RED: failing sign-in tests** - `88cb360` (test)
2. **Task 1 GREEN: sessions, login service, endpoint, migration** - `bd8e242` (feat)

## Files Created/Modified
- `backend/app/models/user_session.py` - UserSession on table sessions
- `backend/migrations/versions/0002_create_sessions.py` - creates sessions and ix_sessions_user_id
- `backend/app/repositories/user_session.py` - UserSessionRepository singleton
- `backend/app/schemas/auth.py` - LoginRequest
- `backend/app/services/auth.py` - AuthService.login
- `backend/app/api/v1/endpoints/auth.py` - login route and cookie
- `backend/app/core/security.py` - token_digest, new_token, verify_password, DUMMY_HASH
- `backend/app/core/config.py` - SESSION_COOKIE_NAME, SESSION_REMEMBER_DAYS, SESSION_SHORT_HOURS, COOKIE_SECURE
- `backend/tests/conftest.py`, `backend/tests/test_api/test_auth.py` - user fixture and 10 login tests

## TDD Gate Compliance

- RED (`88cb360`): 5 HTTP-level login tests failed on the planned assertions (404 where 200/401 expected); the 7 register tests passed. The session-row tests were added with GREEN because they import `UserSession`, which would have been a collection error rather than a valid RED. The classifier script was not run; RED inspected by hand.
- GREEN (`bd8e242`): full suite 66 passed, ruff and mypy clean.
- K020: removing `max_age` from `set_cookie` made 2 cookie tests fail; restored.

## Decisions Made
None beyond the plan; the label logic is inline in `login` because it has one call site (K008).

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Threat Flags
None. T-01-11, T-01-12 and T-01-13 mitigations are implemented as planned.

## Next Phase Readiness
Plan 14 can add `current_user`, `GET /users/me` and sign-out on the `sessions` table using `token_digest`.

## Self-Check: PASSED
