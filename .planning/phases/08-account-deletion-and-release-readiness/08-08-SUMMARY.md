---
phase: 08-account-deletion-and-release-readiness
plan: 08
subsystem: ui
tags: [react, radix, alertdialog, openapi-typescript, vitest]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: DELETE /api/v1/users/me and GET /api/v1/users/me/owned-rooms (plans 01 and 04)
provides:
  - Profile "Delete account" section with a password-confirmed dialog that lists owned rooms
  - login notice for ?account=deleted
  - accountDeletion flag that keeps the deleting tab off the session-ended notice
affects: [08-verification, readme, release-readiness]

actuals:
  tokens: 5472
  tasks: 2
  commits: 4

plan_head_before: 65e0510f75710ccf69b17faf0727ebb4928e55f6
plan_head_after: 33651165999220b38bc3512301057413018b5564

tech-stack:
  added: []
  patterns:
    - "module-level flag in the API client read by both the 401 hook and the socket's endSession"

key-files:
  created:
    - frontend/src/api/client.test.ts
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/api/client.ts
    - frontend/src/components/ConfirmDialog.tsx
    - frontend/src/pages/ProfilePage.tsx
    - frontend/src/pages/ProfilePage.test.tsx
    - frontend/src/pages/LoginPage.tsx
    - frontend/src/pages/LoginPage.test.tsx
    - frontend/src/ws/socket.ts
    - frontend/src/ws/socket.test.ts

key-decisions:
  - "Dialog shows the 'These rooms will be deleted...' sentence only when the user owns rooms; with none it shows only 'You own no rooms.'"
  - "The flag check sits in endSession so the 4401 close and the 401 reconnect probe share it"

patterns-established:
  - "ConfirmDialog takes optional children between description and error"

requirements-completed: [AUTH-10, AUTH-11]

duration: 3min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "Profile page Delete account section and dialog: password field, Cancel focused, owned rooms listed or 'You own no rooms.', consequence text"
    requirement: AUTH-10
    verification:
      - kind: unit
        ref: "frontend/src/pages/ProfilePage.test.tsx#ProfilePage delete account"
        status: pass
    human_judgment: false
  - id: D2
    description: "Successful deletion loads /login?account=deleted and the login page shows 'Your account has been deleted.'; a 403 keeps the dialog open with the server message"
    requirement: AUTH-10
    verification:
      - kind: unit
        ref: "frontend/src/pages/ProfilePage.test.tsx and frontend/src/pages/LoginPage.test.tsx"
        status: pass
    human_judgment: false
  - id: D3
    description: "While the deletion is in flight the deleting tab's 4401 close and any 401 never go to /login?session=ended; a wrong password re-arms them"
    requirement: AUTH-10
    verification:
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts, frontend/src/api/client.test.ts, frontend/src/pages/ProfilePage.test.tsx"
        status: pass
    human_judgment: false
---

# Phase 8 Plan 08: Delete account UI Summary

**Profile-page account deletion: password-confirmed alertdialog listing owned rooms, login notice, and a pending flag that keeps the deleting tab off the session-ended screen**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-29T09:52:45Z
- **Completed:** 2026-11-29T09:55:00Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- /profile has a Delete account section; the dialog (first focus on Cancel) lists owned rooms as "#name — N member(s)" or "You own no rooms.", states the consequences, and takes the current password.
- 204 does a full page load of /login?account=deleted, where the login page shows "Your account has been deleted."; 403 and 409 show the server message in the open dialog.
- `accountDeletion.pending` suppresses the 401 redirect in the API client and the 4401 / 401-probe handling in `endSession`; it is reset on error, so a wrong password leaves the socket live.
- ConfirmDialog gained an optional `children` slot; API types regenerated.

## Task Commits

1. **Task 1: delete the account from /profile (tracer)** - `ef6593e` (test, RED), `5c5c243` (feat)
2. **Task 2: deleting tab never shows session-ended notice** - `33c02dc` (test, RED), `3365116` (feat)

**Plan metadata:** committed with this summary (docs)

## Files Created/Modified
- `frontend/src/pages/ProfilePage.tsx` - Delete account section, dialog, DELETE and owned-rooms calls
- `frontend/src/components/ConfirmDialog.tsx` - children slot
- `frontend/src/api/client.ts` - `accountDeletion` flag gating the 401 redirect
- `frontend/src/ws/socket.ts` - `endSession` honours the flag
- `frontend/src/pages/LoginPage.tsx` - account=deleted notice
- `frontend/src/api/schema.d.ts` - regenerated
- `frontend/src/api/client.test.ts` - new; 401 handling with and without the flag

## Decisions Made
See key-decisions; otherwise followed the plan.

## Deviations from Plan

None - plan executed exactly as written.

Tracer verify (gen:api, vitest, lint, build, label grep in dist) passed end to end before Task 2. K020 mutation proof: removing the onError reset fails the wrong-password test; removing the flag checks fails the 4401 and client tests (seen RED before the GREEN commit).

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Next Phase Readiness
Profile deletion UI is complete; the rest of phase 08 continues with the remaining plans.

## Self-Check: PASSED
- Files exist: client.test.ts, ProfilePage.tsx, ConfirmDialog.tsx, client.ts, socket.ts, LoginPage.tsx, schema.d.ts
- Commits ef6593e, 5c5c243, 33c02dc, 3365116 are on the branch
- Full frontend suite 522 passed, lint and build exit 0

---
*Phase: 08-account-deletion-and-release-readiness*
*Completed: 2026-11-29*
