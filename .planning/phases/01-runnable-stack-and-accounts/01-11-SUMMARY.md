---
phase: 01-runnable-stack-and-accounts
plan: 11
subsystem: database
tags: [sqlalchemy, alembic, pytest, testcontainers, postgres-18]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: migration 0001 creating users, Base and get_db, Alembic env (plan 01-02)
provides:
  - User model on users, registered through the app.models.models hub
  - BaseRepository generic CRUD (flush only) and the user_repository singleton
  - tests/conftest.py on a throwaway postgres:18-alpine container with a savepoint db fixture and ASGI client
  - test_migrations_match_models, proving migration 0001 matches the models including CHECK names
  - DB-level proof that upper-case emails and malformed usernames are refused
affects: [01-12, 01-03, backend tests]

actuals:
  tokens: 2415
  tasks: 2
  commits: 2
plan_head_before: 2cfb5c9c073c8bf677da6f65d3714b8933cd7446
plan_head_after: 97a3ebcf20eca8f7fec104dfe4130aed788cba11

tech-stack:
  added: []
  patterns:
    - "tests run on a session-scoped throwaway Postgres container; each test joins a savepoint and rolls back"
    - "migration drift test: upgrade head on an empty database, alembic check, then compare CHECK constraint names per table"
    - "repositories flush, services commit"

key-files:
  created:
    - backend/app/models/__init__.py
    - backend/app/models/user.py
    - backend/app/models/models.py
    - backend/app/repositories/__init__.py
    - backend/app/repositories/base.py
    - backend/app/repositories/user.py
    - backend/tests/__init__.py
    - backend/tests/conftest.py
    - backend/tests/test_migrations.py
    - backend/tests/test_repositories/__init__.py
    - backend/tests/test_repositories/test_user.py
  modified:
    - backend/migrations/env.py

key-decisions:
  - "Phase 1 repositories bind pydantic.BaseModel for both schema type parameters and receive dicts: users create carries password_hash, which no wire schema holds, and no client-facing update exists in this phase (AUTH-03 makes username and email immutable); no empty UserUpdate class is written (K001)"

requirements-completed: [AUTH-02, AUTH-03]

duration: 3 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 11: User Model, Repository and Test Scaffold Summary

**User model and BaseRepository on a throwaway Postgres 18 test scaffold, with alembic check plus CHECK-name comparison proving migration 0001 matches the models and DB-level refusal of upper-case emails and malformed usernames**

## Performance

- **Duration:** 3 min
- **Completed:** 2026-11-27
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- `User` model mirrors migration 0001 exactly (unique constraints and both CHECKs); `env.py` imports the model hub so `target_metadata` sees every table.
- Test scaffold: `database_url` (postgres:18-alpine via testcontainers), `db_engine`, savepoint `db`, `client`.
- `test_migrations_match_models` fails on column type drift and on a renamed CHECK (K020 mutations run: `String(40)` and `ck_users_email_low` both failed it).
- `test_check_constraints_refuse_bad_rows` fails when the email CHECK is dropped from the model (K020 mutation run: DID NOT RAISE).

## Task Commits

1. **Task 1: User model matches migration 0001, proven by alembic check** - `a96bab0` (feat)
2. **Task 2: User repository writes through BaseRepository, DB refuses bad rows** - `97a3ebc` (feat)

## Files Created/Modified
- `backend/app/models/user.py` - User on users
- `backend/app/models/models.py` - registration hub
- `backend/migrations/env.py` - imports the hub
- `backend/app/repositories/base.py` - generic CRUD, flush only
- `backend/app/repositories/user.py` - UserRepository and singleton
- `backend/tests/conftest.py` - throwaway Postgres fixtures
- `backend/tests/test_migrations.py` - migration drift proof
- `backend/tests/test_repositories/test_user.py` - round trip and CHECK refusals

## Decisions Made
- Repository schema type parameters are `pydantic.BaseModel` with dict input in Phase 1 (recorded deviation from the schema-family rule, K001).

## Deviations from Plan

### TDD gate note

RED for both tasks was a collection error (missing `app.models.models`, missing `app.repositories.user`), as the plan specifies, not an assertion failure. No separate `test(...)` commit was made: the plan commits per task, so test and implementation share one `feat` commit per task. Falsifiability was shown by the K020 mutations above.

### Auto-fixed Issues

**1. [Rule 3 - Blocking] ruff E501 on the verbatim BaseRepository template**
- **Found during:** Task 2
- **Issue:** three template lines exceed the 100-column ruff limit
- **Fix:** `ruff format` re-wrapped them; no behaviour change
- **Files modified:** backend/app/repositories/base.py
- **Committed in:** 97a3ebc

**2. [Rule 3 - Blocking] unused `import app.models.models` removed from test_migrations.py**
- **Found during:** Task 1
- **Issue:** `ruff --fix` flagged it unused; the models are registered by `tests/conftest.py` and by `migrations/env.py` during `command.upgrade`
- **Files modified:** backend/tests/test_migrations.py
- **Committed in:** a96bab0

**Total deviations:** 2 auto-fixed (2 blocking). **Impact:** none on behaviour.

## Issues Encountered
None. Alembic emits a DeprecationWarning about `path_separator` in `alembic.ini`; pre-existing config, not touched.

## Known Stubs
None.

## Threat Flags
None.

## User Setup Required
None - no external service configuration required. Tests need a running Docker daemon.

## Next Phase Readiness
Plan 01-12 can add schemas and services on top of `user_repository` and the `db`/`client` fixtures.

## Self-Check: PASSED
- All 11 created files and the modified `env.py` exist; commits `a96bab0` and `97a3ebc` are on the branch.
- Plan verification: `pytest -q` 5 passed, `ruff check .` and `mypy app` exit 0.
