---
phase: 01-runnable-stack-and-accounts
plan: 02
subsystem: infra
tags: [docker-compose, postgres-18, alembic, fastapi, uv, pydantic-settings]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: approved backend/uv.lock and pinned pyproject.toml (plan 01-01)
provides:
  - docker-compose.yml with db and backend services, healthcheck-gated start, db-data volume at /var/lib/postgresql
  - backend image built from the approved uv.lock
  - Settings (API_V1_STR, PROJECT_NAME, DATABASE_URL) that need no .env
  - Alembic wired to settings.DATABASE_URL with migration 0001 creating users
  - FastAPI app with lifespan and /health
affects: [01-11, 01-12, 01-13, backend, docker]

actuals:
  tokens: 1771
  tasks: 1
  commits: 1
plan_head_before: 2452a6e398f18e7d19a4e3cd9acbf7966c91ad2a
plan_head_after: c61bfb122a3ca5e5a61173453a9967c578a2bb18

tech-stack:
  added: []
  patterns:
    - "compose command runs alembic upgrade head then exec uvicorn; no entrypoint script"
    - "env_ignore_empty=True so empty compose variables fall back to Settings defaults"
    - "one postgresql+psycopg URL serves async app and sync Alembic"

key-files:
  created:
    - docker-compose.yml
    - backend/Dockerfile
    - backend/.dockerignore
    - backend/alembic.ini
    - backend/migrations/env.py
    - backend/migrations/script.py.mako
    - backend/migrations/versions/0001_create_users.py
    - backend/app/__init__.py
    - backend/app/main.py
    - backend/app/core/__init__.py
    - backend/app/core/config.py
    - backend/app/core/lifespan.py
    - backend/app/db/__init__.py
    - backend/app/db/base.py
  modified: []

key-decisions:
  - "Tracer stops at the migrated database; register path through nginx and the SPA is closed by plan 13"
  - "Alembic env.py is a flat script (offline/online branch) with no helper functions"

requirements-completed: [DEPL-01]

coverage:
  - id: D1
    description: "docker compose up with no .env builds the backend image from uv.lock and starts db and backend healthy"
    requirement: DEPL-01
    verification:
      - kind: integration
        ref: "docker compose up -d --build --wait"
        status: pass
    human_judgment: false
  - id: D2
    description: "alembic upgrade head runs before uvicorn and creates users with named unique and CHECK constraints"
    requirement: DEPL-01
    verification:
      - kind: integration
        ref: "docker compose exec -T db psql -U chat -d chat -tAc \"select to_regclass('public.users')\""
        status: pass
    human_judgment: false
  - id: D3
    description: "No compose service publishes a host port"
    verification:
      - kind: other
        ref: "docker compose config --format json, published-port set is []"
        status: pass
    human_judgment: false

duration: 2 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 02: Compose stack tracer Summary

**docker compose up builds the backend image from the approved uv.lock, starts Postgres 18, runs Alembic migration 0001 (users with case and charset CHECKs) and serves FastAPI /health, with no .env and no published ports**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-27T12:30:15Z
- **Completed:** 2026-11-27T12:31:42Z
- **Tasks:** 1
- **Files modified:** 14

## Accomplishments
- Compose services db and backend, backend gated on db service_healthy, both healthy under `--wait`
- Backend image: python:3.13-slim-trixie, uv 0.13.10, `uv sync --locked --no-dev`
- users table verified in the compose database: uq_users_email, uq_users_username, ck_users_email_lower, ck_users_username_format; `alembic current` reports 0001 (head)
- ruff check, ruff format --check and mypy app all clean

## Task Commits

1. **Task 1: docker compose up migrates Postgres to the users table and serves the backend** - `c61bfb1` (feat)

**Plan metadata:** committed separately (docs: complete plan)

## Files Created/Modified
- `docker-compose.yml` - db (postgres:18-alpine, volume at /var/lib/postgresql) and backend services
- `backend/Dockerfile`, `backend/.dockerignore` - image from the approved lockfile
- `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/script.py.mako` - Alembic on settings.DATABASE_URL
- `backend/migrations/versions/0001_create_users.py` - users table
- `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/core/lifespan.py`, `backend/app/db/base.py` and three empty `__init__.py` - app skeleton

## Decisions Made
- Followed plan as specified. env.py uses `prepend_sys_path = .` in alembic.ini so `app` imports resolve from the image WORKDIR.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. Tracer `<verify>` passed on first run, so the expansion gate (re-run verify) was satisfied without a fix.

## Known Stubs
None.

## Threat Flags
None. T-01-03 mitigated (published-port set empty); T-01-SC mitigated (only `uv sync --locked`).

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 11 adds the User model, `import app.models.models` in env.py and the test scaffold; plan 12 adds the first router and its `include_router` line; plan 13 adds web/nginx.
- The compose stack was torn down (`docker compose down -v`) after verification.

---
*Phase: 01-runnable-stack-and-accounts*
*Completed: 2026-11-27*

## Self-Check: PASSED

All 14 files present; commit c61bfb1 is an ancestor of HEAD.
