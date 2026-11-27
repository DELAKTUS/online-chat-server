---
phase: 02-realtime-room-chat
plan: 12
subsystem: frontend
tags: [react, tanstack-query, useMutation, sessions]
requires:
  - phase: 02-realtime-room-chat
    provides: "DELETE /api/v1/sessions/{session_id} (plan 06) and the generated client types"
provides:
  - "Log out button per non-current row on the Sessions screen, DELETE mutation with refetch and inline error"
affects: []
actuals:
  tokens: 4000
  tasks: 1
  commits: 1
plan_head_before: c9e5e64da18e84b6034112c2b08b07bb7323ae39
plan_head_after: 4e2c840b2939d0b27b5165789904bef92de0daf0
commits: 1
tech-stack:
  added: []
  patterns:
    - "Single useMutation per page; pending state keyed by mutation variables so only the clicked row disables"
key-files:
  created: []
  modified:
    - frontend/src/pages/SessionsPage.tsx
    - frontend/src/pages/SessionsPage.test.tsx
key-decisions:
  - "No confirmation dialog on Log out (D-36, D-39); the current row keeps its Current session mark and has no button"
requirements-completed: [SESS-02]
coverage:
  - id: D1
    description: "Log out button on every non-current Sessions row, DELETE then refetch, error under the table"
    requirement: SESS-02
    verification:
      - kind: unit
        ref: "frontend/src/pages/SessionsPage.test.tsx#offers Log out on every row except the current one"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/SessionsPage.test.tsx#deletes the session without a dialog and drops the row after the refetch"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/SessionsPage.test.tsx#shows the error and keeps the row when the delete fails"
        status: pass
    human_judgment: false
duration: 1 min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 12: Sessions Log out Summary

**Sessions screen gets a per-row Log out button that DELETEs /api/v1/sessions/{id} with no dialog, refetches the list, and shows failures under the table**

## Performance

- **Duration:** 1 min
- **Tasks:** 1
- **Files modified:** 2

## Accomplishments
- Every non-current session row has a Log out button; the current row keeps "Current session" and has none
- One useMutation calls the DELETE endpoint, invalidates the sessions query on success, and renders errorMessage(error) under the table on failure
- Button disables only on the row whose request is pending

## Task Commits

1. **Task 1: Log out on every session row except the current one** - `4e2c840` (feat)

## Files Created/Modified
- `frontend/src/pages/SessionsPage.tsx` - Log out button, DELETE mutation, error line
- `frontend/src/pages/SessionsPage.test.tsx` - three tests: button placement, delete flow without dialog, failure keeps row

## Decisions Made
None - followed plan as specified.

## Deviations from Plan

None - plan executed exactly as written. Click events use `fireEvent` because `@testing-library/user-event` is not installed. K020 proof: forcing the current row to render a button turned 4 of 6 tests red, restored afterwards.

## Issues Encountered
None

## Next Phase Readiness
Ready for 02-13.

## Self-Check: PASSED
- FOUND: frontend/src/pages/SessionsPage.tsx, frontend/src/pages/SessionsPage.test.tsx
- FOUND: commit 4e2c840
- `grep -c 'Log out'` on SessionsPage.tsx >= 1; tests, lint, build all pass
