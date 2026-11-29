---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 14
subsystem: ui
tags: [react, radix, dropdown-menu, dialog, friend-requests, user-bans, vitest]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: FriendRequestForm with a fixed username (plan 10), BanUserDialog (plan 11), dialog right panel branch (plan 13)
provides:
  - MemberMenu, a Radix DropdownMenu on a member name with Send friend request and Ban user
  - Send friend request to {username} dialog reusing FriendRequestForm
  - RightPanel room Members rows using MemberMenu for every member except the viewer
affects: [07-15, room-member-list]

actuals:
  tokens: 3279
  tasks: 2
  commits: 5
plan_head_before: 40cf8ce6788f9372941fc0b80ed83dd666ffdc80
plan_head_after: 3453eb5bda52b932db8272ae97fd786878972a13

tech-stack:
  added: []
  patterns:
    - "Menu choice stored in a ref and acted on in onCloseAutoFocus so the dialog opens after the menu has released focus (same as MessageActionsMenu)"

key-files:
  created:
    - frontend/src/components/MemberMenu.tsx
    - frontend/src/components/MemberMenu.test.tsx
  modified:
    - frontend/src/components/RightPanel.tsx
    - frontend/src/components/RightPanel.test.tsx
    - frontend/src/rooms/ManageRoomDialog.test.tsx

key-decisions:
  - "The menu sits on the Members list rows only; the Owner line and the Admins list stay plain (D-06)"
  - "No row gets a menu until useMe has loaded, so the viewer's own row never flashes a trigger"

patterns-established:
  - "One ACTIONS table drives both menu items, so the menu holds exactly the two user-level entries"

requirements-completed: [FRND-03, FRND-06]

coverage:
  - id: D1
    description: "Click or keyboard on another member's name in a room opens a menu with only Send friend request and Ban user; the viewer's row is plain"
    requirement: FRND-03
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#RightPanel member menu"
        status: pass
    human_judgment: false
  - id: D2
    description: "Send friend request opens the Send friend request to bob dialog posting to /api/v1/friend-requests/ with the Contacts form's success line, refusals and crossing Accept/Decline"
    requirement: FRND-03
    verification:
      - kind: unit
        ref: "frontend/src/components/MemberMenu.test.tsx#MemberMenu friend request dialog"
        status: pass
    human_judgment: false
  - id: D3
    description: "Ban user opens the Ban bob? confirmation and posts to /api/v1/user-bans/"
    requirement: FRND-06
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#RightPanel member menu confirms and bans the chosen member"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 14: Room member menu Summary

**Radix member menu on every other room member's name: Send friend request (dialog reusing FriendRequestForm) and Ban user (BanUserDialog), with the viewer's own row left plain**

## Performance

- **Duration:** 3 min
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- MemberMenu wraps the presence marker as a keyboard-openable trigger; items come from one ACTIONS table, so the menu holds only the two user-level actions and no room moderation.
- The friend-request dialog reuses FriendRequestForm with a fixed username, so the success line, the refusal texts and the crossing-request Accept/Decline are the Contacts page's own.
- RightPanel Members rows use MemberMenu for everyone except the viewer; the dialog branch and the Owner/Admins lists are unchanged.

## Task Commits

1. **Task 1: member menu on every other member's row** - `9d48291` (test), `7b3606f` (feat)
2. **Task 2: friend-request dialog from the member menu** - `1bb61fb` (test), `3133941` (feat)
3. **Deviation: Phase 6 assertion update** - `3453eb5` (test)

## Files Created/Modified
- `frontend/src/components/MemberMenu.tsx` - user-level member menu, friend-request dialog, ban confirmation
- `frontend/src/components/MemberMenu.test.tsx` - dialog fields, send, refusals, crossing request
- `frontend/src/components/RightPanel.tsx` - Members rows render MemberMenu except the viewer's
- `frontend/src/components/RightPanel.test.tsx` - member menu tests (rows, two items, ban post, dialog chat)
- `frontend/src/rooms/ManageRoomDialog.test.tsx` - Phase 6 "member rows free of menus" assertion rewritten

## Decisions Made
- Menu on Members list rows only (D-06 names the member list).
- Menu is withheld until the viewer is known, so the own-row rule cannot be violated while `useMe` loads.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Phase 6 test contradicted D-39**
- **Found during:** Task 2 full-suite run
- **Issue:** `ManageRoomDialog.test.tsx` asserted the right-panel member rows hold no buttons; this plan adds them by design.
- **Fix:** Replaced it with an assertion that the opened member menu holds exactly Send friend request and Ban user (no room moderation).
- **Files modified:** frontend/src/rooms/ManageRoomDialog.test.tsx
- **Verification:** full frontend suite 510 passed
- **Committed in:** 3453eb5

**2. [Process] Commit trailer**
- The dispatch reminder asked for a Co-Authored-By trailer; the user's global rule K026 and its commit hook forbid it, so commits carry none.

---

**Total deviations:** 1 auto-fixed (1 bug)
**Impact on plan:** None on scope; the stale test encoded the Phase 6 placeholder this plan replaces.

## TDD Gate Compliance

- RED `9d48291`: 3 of 4 member-menu tests failed on `findByRole("button", { name: /bob/ })` (no trigger yet). The dialog-chat test passed already, as it asserts an absence. Semantic assessment: target tests ran and failed on the planned assertion.
- GREEN `7b3606f`. Own-row test mutation-checked (viewer given a trigger makes it fail, K020).
- RED `1bb61fb`: all 5 MemberMenu tests failed with `Unable to find role="dialog" and name "Send friend request to bob"`; GREEN `3133941`.
- For this RED the Task 1 commit shipped MemberMenu without the friend dialog so the Task 2 RED could fail honestly.

## Issues Encountered
None

## Known Stubs
None

## User Setup Required
None - no external service configuration required.

## Verification
- `npm --prefix frontend test`: 28 files, 510 tests passed
- `npm --prefix frontend run lint`: clean; `npm --prefix frontend run build`: built, "Send friend request to " present in dist/assets
- Acceptance greps: MemberMenu in RightPanel.tsx = 2; DropdownMenu.Item in MemberMenu.tsx = 2; "Send friend request to " = 1; FriendRequestForm = 2

## Next Phase Readiness
Plan 07-15 can proceed; the room member list now carries both user-level actions.

## Self-Check: PASSED
- Created files exist; commits 9d48291, 7b3606f, 1bb61fb, 3133941, 3453eb5 are ancestors of HEAD.

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
