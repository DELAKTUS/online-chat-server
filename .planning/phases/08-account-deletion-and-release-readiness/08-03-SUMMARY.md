---
phase: 08-account-deletion-and-release-readiness
plan: 03
subsystem: auth
tags: [postgres, alembic, sqlalchemy, fastapi, usernames]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: DELETE /api/v1/users/me (plan 01)
provides:
  - usernames registry table (pk_usernames) with fk_users_username, migration 0012 with backfill
  - UserRepository.create writes the registry row before the users row
  - AuthService.create_user(db, *, email, username, password) shared creation path, no commit
affects: [08-05, 08-06, 08-07, 08-10, phase-09, phase-10]

actuals:
  tokens: 8000
  tasks: 3
  commits: 3
plan_head_before: 72d61ae1fd3dfe4143c041cf11b06e07365cc382
plan_head_after: a1f605d2816b7dc7c87bae559c40aaddf3fb9c8d

tech-stack:
  added: []
  patterns: [registry table the database enforces, creation below the HTTP rate limiter]

key-files:
  created:
    - backend/app/models/username.py
    - backend/migrations/versions/0012_create_usernames.py
  modified:
    - backend/app/models/user.py
    - backend/app/models/models.py
    - backend/app/repositories/user.py
    - backend/app/services/auth.py
    - backend/tests/test_api/test_auth.py
    - backend/tests/test_api/test_users.py
    - backend/tests/test_migrations.py
    - backend/tests/test_services/test_message.py
    - backend/tests/test_repositories/test_password_reset.py

key-decisions:
  - "D-11 outcome: retire (user answer, orchestrator session 2026-11-29)"
  - "Registry insert lives in UserRepository.create so every writer gets it with no per-caller change"
  - "create_user lives on AuthService; the reserved-name check stays in UserCreate for the public route only"

requirements-completed: [AUTH-10]

duration: 5 min
completed: 2026-11-29
status: complete
---

# Phase 8 Plan 03: Username Registry Summary

**A one-column usernames registry that the database enforces retires deleted names forever (409 on re-register), the email frees at once, and AuthService.create_user is the one creation path below the rate limiter.**

D-11 outcome: retire

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-29T09:03:40Z
- **Completed:** 2026-11-29T09:08:15Z
- **Tasks:** 3 (Task 1 was the D-11 decision, answered by the user before this run)
- **Files modified:** 11

## Accomplishments
- Task 1: D-11 answered "retire" by the user; recorded above.
- `usernames` table (`pk_usernames`), `users.username` references it (`fk_users_username`, no ON DELETE); migration 0012 backfills from `users` before adding the FK, tested from revision 0011.
- `UserRepository.create` inserts the registry row first; no code deletes a registry row (`grep -rn 'delete(RegisteredUsername' backend/app` prints nothing).
- `AuthService.create_user` hashes, inserts, flushes, never commits; `pk_usernames` and `uq_users_username` answer 409 "Username already taken", `uq_users_email` 409 "Email already registered". `register` calls it after the limiter, then commits. Reserved names such as "admin" pass through create_user.
- A deleted account's email registers again (201); a deleted username answers 409 in any case, every time.

## Task Commits

1. **Task 1: D-11 decision** - no commit (checkpoint answered: retire)
2. **Task 2: registry and create_user** - `fbc3c1b` (test, RED), `546eac8` (feat, GREEN)
3. **Task 3: committing tests still create users** - `a1f605d` (test)

**Plan metadata:** committed after this file (docs: complete plan)

## TDD Gate Compliance

RED `fbc3c1b`: target tests failed on their assertions (`[201, 409] == [409, 409]`, `201 == 409`), the create_user test on the missing method (`AttributeError`), the backfill test on the missing `usernames` relation. GREEN `546eac8` passes them. Mutation proof (K020): with `on_conflict_do_nothing()` on the registry insert, both retired-name tests failed (201 instead of 409); reverted.

## Files Created/Modified
- `backend/app/models/username.py` - RegisteredUsername model, table usernames
- `backend/migrations/versions/0012_create_usernames.py` - table, backfill, FK
- `backend/app/models/user.py` - users.username FK to the registry
- `backend/app/repositories/user.py` - create writes the registry row first
- `backend/app/services/auth.py` - create_user, register delegates to it
- `backend/tests/...` - retired-name, email-free, create_user, backfill tests; fixtures that commit

## delete(User) audit in backend/tests

| Hit | Disposition |
|-----|-------------|
| test_services/test_pair_lock.py:92 | committed cleanup of uuid-suffixed names; left |
| test_repositories/test_password_reset.py:43 | committed cleanup; fixed (uuid-suffixed username) |
| test_repositories/test_attachment.py:121 | savepoint-joined db; rollback removes the registry row; left |
| test_repositories/test_message.py:36, :93 | savepoint-joined db; left |
| test_api/test_messages.py:426 | savepoint-joined db; left |

TRUNCATE audit: `test_services/test_message.py` fixed (`TRUNCATE usernames, users, chats`); `test_services/test_races/conftest.py` (added by plan 02) truncates every table in `Base.metadata.sorted_tables`, so it already includes usernames.

## Decisions Made
- Registry insert in `UserRepository.create` (not only create_user): the 20 direct repository calls in tests keep working (K006).
- `scripts/explain_plans.py` bulk user insert is not touched; plan 06 adds its registry insert.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] test_me_returns_a_reserved_username renamed a user without a registry row**
- **Found during:** Task 2 (full suite)
- **Issue:** `user.username = "admin"` violated fk_users_username
- **Fix:** the test adds the `RegisteredUsername("admin")` row first
- **Files modified:** backend/tests/test_api/test_users.py
- **Commit:** 546eac8

---

**Total deviations:** 1 auto-fixed (1 blocking). **Impact:** test-only, no scope creep.

## Issues Encountered
- Full-suite run after Task 2 showed 1 failure and 3 errors from usernames left behind by committing tests (duplicate key); fixed by Task 3, suite then 847 passed.

## Verification
- `uv --directory backend run pytest -q`: 847 passed; ruff check, ruff format --check, mypy app, `alembic heads` (one head, 0012) clean.
- `scripts/smoke.py` duplicate-username step not run here (needs the compose stack; plan 10 CI gate); the same 409 text is covered by test_auth.py.

## Known Stubs
None.

## Threat Flags
None.

## Next Phase Readiness
Plans 05, 06 and 10 read `D-11 outcome: retire`. Plan 06 must add registry rows to the bulk insert in scripts/explain_plans.py.

## Self-Check: PASSED
