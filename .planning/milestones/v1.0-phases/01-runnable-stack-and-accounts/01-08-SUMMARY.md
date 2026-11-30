---
phase: 01-runnable-stack-and-accounts
plan: 08
subsystem: ui
tags: [react, react-query, openapi-fetch, sessions, change-password]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: sessions list and change-password endpoints (plans 05, 06), login/register screens
provides:
  - Sessions screen listing browser label, IP, sign-in and expiry with the current session marked
  - Change password screen with client-side length and match checks and server 403 handling
  - Header links Sessions and Change password beside Sign out, routes /sessions and /change-password
affects: [phase-02-top-menu, phase-08-readme]

actuals:
  tokens: 7000
  tasks: 2
  commits: 2
plan_head_before: b419332828e13291d85a33defb9a614433a36d44
plan_head_after: 10d20dce9ea53b3b12f3c06e969162d0aab4836c

tech-stack:
  added: []
  patterns:
    - "page-level useQuery/useMutation over openapi-fetch client, errors through errorMessage"
    - "component tests stub fetch and window.location.assign to prove a 403 does not trigger the 401 redirect"

key-files:
  created:
    - frontend/src/pages/SessionsPage.tsx
    - frontend/src/pages/ChangePasswordPage.tsx
    - frontend/src/pages/SessionsPage.test.tsx
    - frontend/src/pages/ChangePasswordPage.test.tsx
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/components/AppLayout.tsx
    - frontend/src/App.tsx
    - frontend/biome.json

key-decisions:
  - "Sessions and Change password live as header links beside Sign out until the Phase 2 top menu"

requirements-completed: [SESS-01, AUTH-08, SESS-04]

duration: 41 min
completed: 2026-11-27
status: complete

coverage:
  - id: D1
    description: "Sessions screen lists each session with browser label, IP, sign-in and expiry and marks the current one"
    requirement: SESS-01
    verification:
      - kind: unit
        ref: "frontend/src/pages/SessionsPage.test.tsx#lists each session and marks only the current one"
        status: pass
    human_judgment: false
  - id: D2
    description: "Change password form refuses short or mismatched input, shows the server's 403 message without signing out, confirms and clears on success"
    requirement: AUTH-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChangePasswordPage.test.tsx"
        status: pass
    human_judgment: false
  - id: D3
    description: "Two real browsers each see both sessions with their own row marked, and the other session survives a password change"
    requirement: SESS-04
    verification: []
    human_judgment: true
    rationale: "Needs two real browsers with separate cookie jars and real User-Agent strings; the stack rebuild could not run offline"
---

# Phase 1 Plan 08: Sessions and Change Password Summary

**Sessions table with current-session marker and a Change password form (client-side length/match checks, server 403 message) reachable from header links, with 7 falsifiability-checked component tests**

## Performance

- **Duration:** 41 min
- **Started:** 2026-11-27T12:57:00Z
- **Completed:** 2026-11-27T13:38:00Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- Sessions screen: table of Browser, IP address, Signed in, Expires, with "Current session" on the current row and "Unknown" for a missing IP
- Change password screen: Current/New/Confirm fields, "Password must be at least 8 characters" and "Passwords do not match" before sending, server message on 403 with the user staying signed in, success message and cleared fields on 204
- Header links and signed-in routes for both screens; regenerated API types include the sessions and password paths

## Task Commits

1. **Task 1: Sessions and Change password screens behind the signed-in header** - `e8213d7` (feat)
2. **Task 2: Component tests for the Sessions and Change password screens** - `10d20dc` (test)

## Files Created/Modified
- `frontend/src/pages/SessionsPage.tsx` - sessions table
- `frontend/src/pages/ChangePasswordPage.tsx` - change password form
- `frontend/src/components/AppLayout.tsx` - Sessions and Change password header links
- `frontend/src/App.tsx` - /sessions and /change-password routes
- `frontend/src/api/schema.d.ts` - regenerated types
- `frontend/biome.json` - ignore generated openapi.json
- `frontend/src/pages/SessionsPage.test.tsx`, `frontend/src/pages/ChangePasswordPage.test.tsx` - component tests

## Decisions Made
- Header links beside Sign out, as the plan specified; the extra empty header cell holds the current-session marker column.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Biome linted the generated openapi.json**
- **Found during:** Task 1
- **Issue:** `gen:api` writes the gitignored `frontend/openapi.json`; `biome check .` then fails on its formatting, so the plan's own verify chain (gen:api, then lint) could never pass
- **Fix:** added `!openapi.json` to `files.includes` in `frontend/biome.json`
- **Files modified:** frontend/biome.json
- **Commit:** e8213d7

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Needed for the verify chain; no scope change.

## Issues Encountered
- `docker compose up -d --build --wait` failed: no network (`lookup auth.docker.io: no such host`), so the rebuilt stack and the two-browser human check were not run. The check is recorded as D3 with `human_judgment: true`.
- K020 proof: mutated each covered path (drop the marker, drop the Unknown fallback, drop mismatch check, drop length check, drop field clearing, swallow the error, 403 mocked as 401) and each mutation failed exactly one named test; sources were restored.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Screens ready for the Phase 2 top menu to take over the header links; ending a selected session (SESS-02) is Phase 2.
- Pending: run the two-browser check from the plan once Docker can pull images.

## Self-Check: PASSED
- FOUND: frontend/src/pages/SessionsPage.tsx, ChangePasswordPage.tsx and both test files
- FOUND commits e8213d7, 10d20dc
- Full frontend suite 28/28, lint and build pass

---
*Phase: 01-runnable-stack-and-accounts*
*Completed: 2026-11-27*
