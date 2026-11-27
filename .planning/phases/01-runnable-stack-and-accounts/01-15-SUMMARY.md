---
phase: 01-runnable-stack-and-accounts
plan: 15
subsystem: auth
tags: [password-reset, fastapi, sqlalchemy, alembic, rate-limit, smtp]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: sessions, rate limiter, security helpers, mail client (plans 06, 07, 09)
provides:
  - password_resets table (revision 0003) and PasswordReset model
  - POST /api/v1/auth/password-reset/request (202, same body for known and unknown emails, inbox_url)
  - POST /api/v1/auth/password-reset/confirm (204, single use, ends every session of the user)
  - PasswordResetRepository.consume via DELETE ... RETURNING
affects: [01-10-forgot-password-screens, phase-08-readme]

actuals:
  tokens: 21000
  tasks: 2
  commits: 2
plan_head_before: a119d0a0d993b79eee509fbe8e040627d7ec93e8
plan_head_after: 856ce0e7b448c0df720325efba315c2465484b53

tech-stack:
  added: []
  patterns:
    - "single-use token consumed by one DELETE ... RETURNING; the row lock serialises concurrent confirms"
    - "mail sent by BackgroundTasks after commit; MailUnavailable logged as a secret-free warning"

key-files:
  created:
    - backend/app/models/password_reset.py
    - backend/app/repositories/password_reset.py
    - backend/migrations/versions/0003_create_password_resets.py
    - backend/tests/test_api/test_password_reset.py
    - backend/tests/test_repositories/test_password_reset.py
  modified:
    - backend/app/core/config.py
    - backend/app/models/models.py
    - backend/app/repositories/user_session.py
    - backend/app/schemas/auth.py
    - backend/app/services/auth.py
    - backend/app/api/v1/endpoints/auth.py
    - backend/tests/conftest.py

key-decisions:
  - "Reset request never reveals whether an email exists; inbox_url depends on SMTP_HOST only"
  - "3 reset requests per 900 s per email, counted for unknown emails too"
  - "Token travels in the URL fragment; only its SHA-256 digest is stored"
  - "Confirm answers 404 (never 401) for used, expired or unknown tokens"

requirements-completed: [AUTH-07, SESS-04, AUTH-12]

coverage:
  - id: D1
    description: "Reset request mails a one-hour hashed-token link, answers alike for unknown emails, replaces older links, is limited to 3 per 900 s and survives a mail outage"
    requirement: AUTH-12
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_password_reset.py"
        status: pass
    human_judgment: false
  - id: D2
    description: "Reset confirm sets the password once, ends every session of that user only, and a concurrent second use finds no row"
    requirement: AUTH-07
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_password_reset.py"
        status: pass
      - kind: integration
        ref: "backend/tests/test_repositories/test_password_reset.py#test_concurrent_consume_lets_exactly_one_through"
        status: pass
    human_judgment: false

duration: 4 min
completed: 2026-11-27
status: complete
---

# Phase 01 Plan 15: Password Reset Server Side Summary

**Emailed-link password reset: hashed single-use one-hour tokens consumed by DELETE ... RETURNING, every session ended on confirm, 3 requests per 900 s per email, enumeration-safe 202 with an inbox_url hint**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-27T13:41:00Z
- **Completed:** 2026-11-27T13:44:30Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- Request endpoint stores only the token digest, mails `PUBLIC_URL/reset-password#token=...`, deletes the user's earlier tokens first, and answers 202 with the same body for any address.
- Confirm endpoint consumes the token in one statement, then updates the hash, deletes the user's sessions and tokens in one commit; no automatic sign-in.
- A two-connection test proves the second concurrent consume waits on the row lock and then gets nothing (RESEARCH assumption A6 holds).
- Full backend suite: 118 passed; ruff and mypy clean.

## Task Commits

1. **Task 1: Reset request** - `920fad2` (feat)
2. **Task 2: Reset confirm and concurrency proof** - `856ce0e` (feat)

## Files Created/Modified
- `backend/app/models/password_reset.py`, `backend/migrations/versions/0003_create_password_resets.py` - table with unique token_hash and indexed user_id
- `backend/app/repositories/password_reset.py` - `consume` and `delete_by_user`
- `backend/app/repositories/user_session.py` - `delete_by_user`
- `backend/app/services/auth.py` - `request_password_reset`, `send_reset_mail`, `confirm_password_reset`, `reset_limiter`
- `backend/app/schemas/auth.py`, `backend/app/api/v1/endpoints/auth.py` - wire shapes and routes
- `backend/tests/conftest.py` - autouse fresh `reset_limiter`

## Decisions Made
See key-decisions; all follow the plan.

## Deviations from Plan

None - plan executed exactly as written.

Observations, not deviations:
- httpx's ASGI transport returned after the background mail task finished, so no explicit await was needed.
- K020 mutation checks: removing the session delete failed the "signed_in_client now 401" test. Turning `consume` into a plain select did NOT fail the API "second time 404" test, because the later `delete_by_user` on tokens already makes a replay 404; the two-connection race test did fail, so single use is covered there.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Next Phase Readiness
Plan 10's Forgot password and Reset password screens can call both endpoints; link the inbox only when `inbox_url` is a string.

## Self-Check: PASSED

---
*Phase: 01-runnable-stack-and-accounts*
*Completed: 2026-11-27*
