---
phase: 01-runnable-stack-and-accounts
plan: 03
subsystem: auth
tags: [pydantic, email-validator, fastapi, react, vitest, biome]
requires:
  - phase: 01-runnable-stack-and-accounts
    provides: register endpoint and Register screen (plans 12 and 13)
provides:
  - Email, Password and username validation shared by register, change and reset
  - 409 mapping by unique constraint name
  - Register screen client-side rules and the frontend test setup
affects: [01-04, 01-05, 01-06]
actuals:
  tokens: 30000
  tasks: 2
  commits: 2
plan_head_before: 89cde3563cef16c4ebe3c06654c58e1f4145bc97
plan_head_after: b111cc51b357fc77fd27e99350d6a2b7a7fe825d
tech-stack:
  added: []
  patterns:
    - "App-scoped Email type: same-length stand-in for a special-use last label, no email_validator module state touched"
    - "errorMessage(error) for every form"
key-files:
  created:
    - backend/tests/test_schemas/__init__.py
    - backend/tests/test_schemas/test_user.py
    - frontend/biome.json
    - frontend/src/test-setup.ts
    - frontend/src/api/errors.ts
    - frontend/src/pages/RegisterPage.test.tsx
  modified:
    - backend/app/schemas/user.py
    - backend/app/services/auth.py
    - backend/tests/test_api/test_auth.py
    - frontend/vite.config.ts
    - frontend/src/pages/RegisterPage.tsx
    - frontend/src/api/client.ts
    - frontend/src/api/schema.d.ts
key-decisions:
  - "Special-use email relaxation lives in the app's Email type only; isolation test proves plain validate_email and EmailStr still refuse a@b.test"
  - "Reserved usernames: D-10 names plus abuse, webmaster, hostmaster, noreply, no-reply, mailer-daemon, xmpp"
  - "Password maximum 128 characters"
requirements-completed: [AUTH-01, AUTH-02, AUTH-03, AUTH-09, UI-01]
coverage:
  - id: D1
    description: "Server refuses duplicate email or username in any case with the two exact 409 messages"
    requirement: AUTH-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_register_duplicate_email_in_other_case_conflicts"
        status: pass
    human_judgment: false
  - id: D2
    description: "Username lowercased, ASCII 3-32, reserved names refused; email special-use domains accepted and lowercased; password 8-128"
    requirement: AUTH-03
    verification:
      - kind: unit
        ref: "backend/tests/test_schemas/test_user.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "Register screen mirrors the rules, shows server messages, survives network failure, cannot double-submit"
    requirement: UI-01
    verification:
      - kind: unit
        ref: "frontend/src/pages/RegisterPage.test.tsx"
        status: pass
    human_judgment: false
duration: 3min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 03: Registration rules Summary

**Server-side registration rules (case-insensitive 409s, reserved and ASCII usernames, app-scoped special-use email domains, 8-128 password) with a tested Register screen that mirrors them.**

## Performance

- **Duration:** 3 min
- **Tasks:** 2
- **Files modified:** 13

## Accomplishments
- Email, Password and username validation in `schemas/user.py`; `.test`, `.local` and `localhost` addresses register, stored lowercased, without altering email-validator process state
- `register` maps `uq_users_email` and `uq_users_username` to distinct 409 messages; other constraints surface as errors
- Register screen: lowercase username while typing, client checks for username, password length and confirmation, pending-disabled button, `errorMessage` for server and network errors
- Vitest jsdom setup and Biome config for later plans

## Task Commits

1. **Task 1: Registration rules on the server** - `e47cedd` (feat)
2. **Task 2: Register screen mirrors the rules** - `b111cc5` (feat)

## Decisions Made
See key-decisions. K020 mutation checks run and reverted: dropping the stand-in swap, clearing the special-use list at module level, dropping final lowercasing, removing `admin`, and on the frontend dropping lowercase, the disabled button, the mismatch and length checks and the TypeError branch each fail a test.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] API client base URL**
- **Found during:** Task 2
- **Issue:** `createClient({ baseUrl: "" })` makes openapi-fetch build a `Request` with a relative URL, which throws a TypeError under jsdom, so no test could reach the mocked fetch
- **Fix:** `baseUrl: window.location.origin` (same origin in the browser, identical behaviour)
- **Files modified:** frontend/src/api/client.ts
- **Commit:** b111cc5

**2. [Rule 3 - Blocking] Regenerated API types**
- **Found during:** Task 2
- **Issue:** `schema.d.ts` was stale after the Email type change (comment-only diff)
- **Fix:** ran `npm run gen:api`
- **Files modified:** frontend/src/api/schema.d.ts
- **Commit:** b111cc5

**3. [Rule 3 - Blocking] Biome formatting config**
- **Issue:** Biome defaults (tabs) reformatted existing 2-space files
- **Fix:** `formatter` in biome.json set to 2 spaces, line width 100; unrelated reformatted files restored
- **Files modified:** frontend/biome.json
- **Commit:** b111cc5

---

**Total deviations:** 3 auto-fixed (3 blocking). **Impact:** no scope creep. TDD RED was verified as a collection failure (missing symbols) and not committed separately; each task is one feat commit.

## Issues Encountered
None

## Known Stubs
None

## Next Phase Readiness
Concurrent same-email registration is backstopped by the unique constraint only; the savepoint fixture shares one connection, so it is not reproduced in a test.

## Self-Check: PASSED
- Files and commits e47cedd, b111cc5 present; backend 56 tests, frontend 9 tests, ruff, mypy, biome and build pass.
