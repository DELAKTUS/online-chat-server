---
phase: 06-private-rooms-and-moderation
plan: 08
subsystem: frontend
tags: [react, radix-dialog, react-virtuoso, tanstack-query, zustand, moderation]
requires:
  - phase: 06-private-rooms-and-moderation
    provides: "plans 01-07 server routes (PATCH/DELETE room members), member.updated and membership.revoked events with cause"
provides:
  - "Manage room dialog (owner and admins) with a Members tab: search, frozen order, virtualised table, D-01 row actions"
  - "Ban and Remove from room confirmation naming the room, DELETE with cause banned or removed"
  - "Per-cause lost-access notice stored only for the room open in the tab, emptied when the room closes"
  - "member.updated handling in the members cache"
affects: [06-09, 06-11]
actuals:
  tokens: 11810
  tasks: 2
  commits: 3
plan_head_before: 59ba1713c3e52470decca8690dd9222dd9635730
plan_head_after: 1ce0c097632e43cff6f5795241340e0954524828
tech-stack:
  added: []
  patterns:
    - "frozen row order derived during render from a search key; live rows looked up from the query cache"
    - "notice written by the event handler only when openChatId matches; setOpenChatId(null) clears the map"
key-files:
  created:
    - frontend/src/chats/useMembers.ts
    - frontend/src/rooms/moderation.ts
    - frontend/src/rooms/ManageRoomDialog.tsx
    - frontend/src/rooms/MembersTab.tsx
    - frontend/src/rooms/ManageRoomDialog.test.tsx
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/components/ConfirmDialog.tsx
    - frontend/src/components/RightPanel.tsx
    - frontend/src/components/RightPanel.test.tsx
    - frontend/src/state/chatStore.ts
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
key-decisions:
  - "ManageRoomDialog stays mounted for every member and hides only its trigger, so a demoted viewer sees the D-06 line"
  - "One ConfirmDialog serves Ban and Remove from room with a cause-dependent title and action label"
  - "Notice stored only when openChatId equals the event chat id; ChatPage stays the only reader"
requirements-completed:
  - UI-07
  - MOD-05
  - MOD-06
  - MOD-02
  - MOD-03
  - MOD-09
coverage:
  - id: D1
    description: "Owner or admin opens Manage room and bans or removes a member through a confirmation naming the room"
    requirement: MOD-05
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#bans after a confirmation that names the room and drops the row"
        status: pass
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#removes with the removed cause and its own texts"
        status: pass
    human_judgment: false
  - id: D2
    description: "Make admin and Remove admin act at once; D-01 action matrix per viewer"
    requirement: MOD-06
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#offers a non-owner admin only what D-01 allows"
        status: pass
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#promotes at once with no confirmation"
        status: pass
    human_judgment: false
  - id: D3
    description: "Per-cause notice for the banned, removed or deleted user's open tab, stored only for the open room and emptied on close"
    requirement: MOD-09
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#membership.revoked"
        status: pass
    human_judgment: false
  - id: D4
    description: "Search, frozen order, live in-place updates, member.updated and the demotion line"
    requirement: UI-07
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#Members tab order, search and live updates"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#replaces the member with the same user id and leaves the others"
        status: pass
    human_judgment: false
  - id: D5
    description: "Dialog layout and visual fit of the 40rem Manage room dialog"
    verification: []
    human_judgment: true
    rationale: "No test asserts spacing or appearance; the reviewer clicks through it"
duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 06 Plan 08: Manage Room Members Tab Summary

**Manage room dialog with a virtualised Members tab (search, frozen order, D-01 row actions), Ban and Remove confirmations, and per-cause lost-access notices stored only for the room open in the tab**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T16:45:56Z
- **Completed:** 2026-11-28T16:49:57Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- Owner and admins open [Manage room] from the right panel, find a member and ban, remove or re-role them; a plain member never sees the button.
- Ban and Remove from room share one confirmation that names the room, focuses Cancel and shows a server refusal inside the open dialog.
- membership.revoked writes the cause-specific notice only when the room is open in that tab; setOpenChatId(null) empties the map, so no stale notice shows later.
- Members tab searches as the user types, keeps its order while open, updates cells in place from presence and member.updated, appends member.joined matches.
- A demoted viewer with the dialog open sees "You are no longer an admin of #room." and only [X].

## Task Commits

1. **Task 1: Tracer, Manage room, Members row, Ban confirmation, per-cause notice** - `b3ce198` (feat)
2. **Task 2: Search, frozen order, member.updated, demotion line** - `546f540` (test, RED), `1ce0c09` (feat, GREEN)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `frontend/src/chats/useMembers.ts` - shared members query, `byUsername`, `STATUS_RANK`
- `frontend/src/rooms/moderation.ts` - `rowActions` (D-01 matrix), `useRoleChange`
- `frontend/src/rooms/ManageRoomDialog.tsx` - trigger, title, close, Members tab, demotion line
- `frontend/src/rooms/MembersTab.tsx` - search, frozen order, TableVirtuoso, row actions, removal confirmation
- `frontend/src/components/ConfirmDialog.tsx` - optional `description`
- `frontend/src/components/RightPanel.tsx` - renders ManageRoomDialog, uses useMembers
- `frontend/src/ws/events.ts` - per-cause notice gated on openChatId, member.updated
- `frontend/src/state/chatStore.ts` - setOpenChatId(null) resets revoked
- `frontend/src/api/schema.d.ts` - regenerated types
- tests: ManageRoomDialog.test.tsx (new), RightPanel.test.tsx, events.test.ts

## Decisions Made
- ManageRoomDialog stays mounted for every member and hides only its trigger so demotion shows the D-06 line instead of the dialog vanishing.
- One ConfirmDialog with a cause-dependent title and action label serves ban and removal.
- ChatPage is unchanged; it stays the only reader of the revoked map.

## Deviations from Plan

None - plan executed exactly as written.

## TDD Gate Compliance

Task 2 (tdd="true"): RED commit `546f540` failed on assertions for the planned behavior (6 tests: order, missing Search member field, unhandled member.updated, missing demotion line); GREEN commit `1ce0c09` passes. Task 1 is a tracer with its tests committed in the same commit.

## Issues Encountered
- react-query cache updates reach the DOM on a timer tick; the live-event tests flush with a zero-delay timer inside act.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None. The tab bar holds only [Members]; plans 09 and 11 add the other tabs as planned.

## Threat Flags

None.

## Next Phase Readiness
- Plan 09 can add the Admins, Banned users and Settings tabs to ManageRoomDialog and reuse useMembers, byUsername and STATUS_RANK; the `["bans", chatId]` key is already invalidated after a ban.

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*

## Self-Check: PASSED
