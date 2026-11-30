---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 03
subsystem: auth
tags: [fastapi, alembic, lifespan, site-admin, settings]

requires:
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: migration head 0012 and the usernames registry (earlier phases), plan 10-02 stack
provides:
  - users.is_admin column (migration 0013), model field and read-schema field exposed on /users/me
  - ADMIN_EMAIL and ADMIN_PASSWORD settings with defaults admin@chat.test / admin12345, passed through compose
  - AuthService.ensure_site_admin, awaited in the lifespan before workers start
affects: [10-05 statistics, 10-06 admin screens, 10-08 README]

plan_head_before: 60e7de657dc44185ebec1b7a50cd2f264828cac1
plan_head_after: d63bb7bae98b1ff8829b9192af1ddfe23e11c211

actuals:
  tokens: 4200
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns:
    - "Settings reuse the Email and Password schema types so env overrides normalize like sign-in"
    - "Startup seeds run in the lifespan unit of work, create-if-missing, warn on conflict"

key-files:
  created:
    - backend/migrations/versions/0013_add_users_is_admin.py
  modified:
    - backend/app/models/user.py
    - backend/app/schemas/user.py
    - backend/app/core/config.py
    - backend/app/services/auth.py
    - backend/app/core/lifespan.py
    - docker-compose.yml
    - backend/tests/test_services/test_auth.py
    - backend/tests/test_core/test_lifespan.py

key-decisions:
  - "is_admin is set by a repository update after create_user, leaving the shared creation function unchanged"
  - "Seed returns when a row named admin exists and never updates it; any 409 from create_user only logs a warning"
  - "Settings use Email and Password types of the user schema, so the seed needs no normalization code"

patterns-established:
  - "Seed test builds Settings(...) to exercise the typed normalization, then patches the singleton"

requirements-completed: [XMPP-07]

coverage:
  - id: D1
    description: "users.is_admin exists, defaults false, and /users/me returns it"
    requirement: XMPP-07
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_auth.py#test_me_reports_a_regular_user_as_not_admin"
        status: pass
      - kind: unit
        ref: "backend/tests/test_services/test_auth.py#test_me_reports_an_admin_user_as_admin"
        status: pass
      - kind: integration
        ref: "backend/tests/test_migrations.py (migrations match models)"
        status: pass
    human_judgment: false
  - id: D2
    description: "First start creates admin from ADMIN_EMAIL/ADMIN_PASSWORD with is_admin true; later starts leave it untouched; conflicts only warn"
    requirement: XMPP-07
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_auth.py#test_ensure_site_admin_creates_the_admin_who_can_sign_in"
        status: pass
      - kind: unit
        ref: "backend/tests/test_services/test_auth.py#test_ensure_site_admin_leaves_an_existing_admin_untouched"
        status: pass
      - kind: unit
        ref: "backend/tests/test_services/test_auth.py#test_ensure_site_admin_warns_and_creates_nothing_when_the_email_is_taken"
        status: pass
      - kind: unit
        ref: "backend/tests/test_services/test_auth.py#test_ensure_site_admin_warns_and_creates_nothing_when_the_name_is_retired"
        status: pass
      - kind: unit
        ref: "backend/tests/test_core/test_lifespan.py#test_the_site_admin_seed_is_awaited_once_before_the_lifespan_yields"
        status: pass
      - kind: e2e
        ref: "docker compose up -d --build --wait, then POST /api/v1/auth/login admin@chat.test / admin12345 answered 200 and /users/me showed is_admin true"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-30
status: complete
---

# Phase 10 Plan 03: Site Admin Seed Summary

**users.is_admin migration plus a create-if-missing admin seed (ADMIN_EMAIL / ADMIN_PASSWORD, defaults admin@chat.test / admin12345) awaited in the lifespan through AuthService.create_user**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-29T20:22:00Z
- **Completed:** 2026-11-29T20:27:00Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments
- Migration 0013 adds users.is_admin (not null, server default false); the read schema returns it on /users/me.
- First backend start on a fresh volume creates user admin with is_admin true; an existing admin row is never updated, promoted or reset, and a taken email or retired name logs a warning and the backend keeps serving.
- Verified on the compose stack: the default login answers 200 and /users/me shows is_admin true. Full backend suite: 1001 passed; ruff and mypy clean.

## Task Commits

1. **Task 1: users.is_admin column, exposed on /users/me** - `878453c` (feat)
2. **Task 2: first start creates the site admin** - `d63bb7b` (feat)

**Plan metadata:** committed with this SUMMARY (docs)

## Files Created/Modified
- `backend/migrations/versions/0013_add_users_is_admin.py` - adds and drops users.is_admin
- `backend/app/models/user.py` - is_admin mapped column
- `backend/app/schemas/user.py` - read schema field is_admin
- `backend/app/core/config.py` - ADMIN_EMAIL, ADMIN_PASSWORD settings
- `backend/app/services/auth.py` - ensure_site_admin
- `backend/app/core/lifespan.py` - awaits the seed before workers start
- `docker-compose.yml` - passes ADMIN_EMAIL and ADMIN_PASSWORD to backend
- `backend/tests/test_services/test_auth.py`, `backend/tests/test_core/test_lifespan.py` - behaviour tests and seed stub

## Decisions Made
- is_admin set via repository update after create_user; create_user stays unchanged for the demo seed and load-test command.
- Settings take the schema Email and Password types, so overrides normalize like sign-in and are length-checked.

## Deviations from Plan

None - plan executed exactly as written.

Note: the commit trailer from the dispatch attribution reminder was omitted because the user's global rule K026 forbids AI-attribution lines in commits.

## Issues Encountered
- `frontend/src/api/schema.d.ts` is generated from the OpenAPI schema and not in this plan's file list, so it was not regenerated; the frontend admin plans (05/06) must run `npm run gen:api` to pick up `is_admin`.

## Known Stubs

None.

## Threat Flags

None - T-10-07 (documented defaults) accepted per plan; T-10-08 mitigated by early return plus tests for name and email collisions.

## User Setup Required

None - ADMIN_EMAIL and ADMIN_PASSWORD are optional overrides on a fresh volume.

## Next Phase Readiness
- Plans 05 and 06 can gate admin screens on users.is_admin; the frontend schema types need regeneration first.

## Self-Check: PASSED
- Created file present: backend/migrations/versions/0013_add_users_is_admin.py
- Commits 878453c and d63bb7b are ancestors of HEAD
- All acceptance_criteria greps pass; plan verification commands pass

---
*Phase: 10-federation-load-test-admin-screens-and-bridge*
*Completed: 2026-11-30*
