---
phase: 01-runnable-stack-and-accounts
plan: 12
subsystem: auth
tags: [fastapi, pwdlib, argon2id, pydantic, sqlalchemy, pytest]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: User model, UserRepository on BaseRepository, savepoint-joined db fixture (plan 11)
provides:
  - POST /api/v1/auth/register answering 201 with id, email, username, created_at
  - hash_password: Argon2id through pwdlib in a worker thread
  - AuthService.register with one commit and 409 on IntegrityError
  - v1 router package mounted in main.py
affects: [01-03, 01-13, auth, sessions]

actuals:
  tokens: 1493
  tasks: 1
  commits: 2
plan_head_before: a3dba93c0282d773e88a0c8ed6f6b94083508650
plan_head_after: caeaa6df7d4468f5db942f3aa0494218cd73278b

tech-stack:
  added: []
  patterns: [endpoint to service to repository registration path, hash before write, IntegrityError to 409]

key-files:
  created:
    - backend/app/core/security.py
    - backend/app/schemas/__init__.py
    - backend/app/schemas/user.py
    - backend/app/services/__init__.py
    - backend/app/services/auth.py
    - backend/app/api/__init__.py
    - backend/app/api/v1/__init__.py
    - backend/app/api/v1/api.py
    - backend/app/api/v1/endpoints/__init__.py
    - backend/app/api/v1/endpoints/auth.py
    - backend/tests/test_api/__init__.py
    - backend/tests/test_api/test_auth.py
  modified:
    - backend/app/main.py

key-decisions:
  - "Duplicate email or username answers one generic 409 for now; plan 03 splits it by constraint name"
  - "No UserUpdate schema: username and email are immutable and no client-facing user update exists in Phase 1"

requirements-completed: [AUTH-01, AUTH-09]

coverage:
  - id: D1
    description: "POST /api/v1/auth/register answers 201 with id, email, username, created_at and no password field"
    requirement: AUTH-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_register_creates_user"
        status: pass
    human_judgment: false
  - id: D2
    description: "Stored password_hash is Argon2id and never the submitted password"
    requirement: AUTH-09
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_register_stores_argon2_hash"
        status: pass
    human_judgment: false
  - id: D3
    description: "A second registration with a taken email answers 409"
    requirement: AUTH-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_register_duplicate_conflicts"
        status: pass
    human_judgment: false

duration: 2min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 12: Register API Summary

**POST /api/v1/auth/register hashing passwords with Argon2id (pwdlib, worker thread) and storing users through the plan 11 repository, 409 on a taken email**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-27T12:35:11Z
- **Completed:** 2026-11-27T12:36:23Z
- **Tasks:** 1
- **Files modified:** 13

## Accomplishments
- `hash_password` runs `PasswordHash.recommended()` (Argon2id) in `asyncio.to_thread`, called before any database write
- `AuthService.register` creates the user, commits once, maps `IntegrityError` to 409 after rollback
- Public `/register` route with `response_model` User (no password or hash field), 201, mounted through `api_router` under `settings.API_V1_STR`
- Three API tests on real Postgres; K020 mutation (`hash_password` returning the plain password) made `test_register_stores_argon2_hash` fail, then restored

## Task Commits

1. **Task 1 RED: failing register API tests** - `a2a152f` (test; 404 on the missing route)
2. **Task 1 GREEN: register endpoint, service, security, schemas, router** - `caeaa6d` (feat)

**Plan metadata:** committed after this file (docs)

## Files Created/Modified
- `backend/app/core/security.py` - Argon2id hashing in a worker thread
- `backend/app/schemas/user.py` - UserBase, UserCreate, UserInDBBase, read schema User
- `backend/app/services/auth.py` - AuthService.register and auth_service singleton
- `backend/app/api/v1/endpoints/auth.py` - POST /register
- `backend/app/api/v1/api.py`, `backend/app/api/v1/__init__.py` - api_router registry
- `backend/app/main.py` - includes api_router
- `backend/tests/test_api/test_auth.py` - register API tests

## Decisions Made
- One generic 409 detail until plan 03 splits email and username by constraint name
- No UserUpdate: nothing in Phase 1 updates a user through the client

## Deviations from Plan

None - plan executed exactly as written. Ruff format reflowed one line in `services/auth.py` before the commit.

## Issues Encountered

None

## User Setup Required

None - no external service configuration required.

## Threat Flags

None. T-01-04 mitigated: response schema has no password or hash field and a test asserts no key contains "password". T-01-SC: no packages added.

## Verification

- `pytest tests/test_api/test_auth.py`: 3 passed; full suite 8 passed
- `ruff check .`, `ruff format --check .`, `mypy app`: clean
- Acceptance greps: status_code=201 = 1, asyncio.to_thread = 1, include_router(api_router = 1, argon2id = 1

## Next Phase Readiness
- Plan 13 can put nginx and the Register screen in front of the route; plan 03 adds email, username and password rules and the constraint-specific 409 messages
- Register accepts any password and username shape at the schema level until plan 03; the database CHECK constraints still reject bad usernames and uppercase emails (500 until then)

## Self-Check: PASSED
- Files and commits `a2a152f`, `caeaa6d` verified present on the phase branch

---
*Phase: 01-runnable-stack-and-accounts*
*Completed: 2026-11-27*
