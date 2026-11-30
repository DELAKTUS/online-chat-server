---
phase: 02-realtime-room-chat
plan: 14
subsystem: ui
tags: [react, radix-alert-dialog, react-virtuoso, tanstack-query]
requires:
  - phase: 02-realtime-room-chat
    provides: members and leave endpoints, useChats, AppLayout, generated API types
provides:
  - RightPanel with room info, owner, admins and a virtualised members list on chat routes
  - Leave room confirmation that lands on the catalog with a notice
  - query key ["members", chatId] for later member events
affects: [02-16, 04-presence, 03-delete-message]
actuals:
  tokens: 9000
  tasks: 2
  commits: 2
plan_head_before: 9e27c48fc3eb345341e7be62409707c5e576e0f3
plan_head_after: f09e0a6fb7663642520b39f10ebc3532dd35ba89
tech-stack:
  added: []
  patterns: ["inline AlertDialog with a plain confirm button so failures keep it open"]
key-files:
  created: [frontend/src/components/RightPanel.tsx, frontend/src/components/RightPanel.test.tsx]
  modified: [frontend/src/components/AppLayout.tsx]
key-decisions:
  - "Admins and Members are sorted on the client with one case-insensitive username comparator; rows keyed by user id"
  - "Leave confirmation stays inline in RightPanel (single call site); Phase 3 extracts it for delete-message"
requirements-completed: [UI-02, ROOM-07]
coverage:
  - id: D1
    description: "Right panel shows Room info, visibility, owner, Admins and Members (N) sorted case-insensitively, only on chat routes"
    requirement: UI-02
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#RightPanel"
        status: pass
    human_judgment: false
  - id: D2
    description: "Members list is virtualised and renders 1,000 members"
    requirement: UI-02
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#virtualises a thousand members"
        status: pass
    human_judgment: false
  - id: D3
    description: "Leave room confirmation, owner notice, failure stays open, success lands on /public-rooms with notice"
    requirement: ROOM-07
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#RightPanel leave room"
        status: pass
    human_judgment: false
duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 14: Right Panel and Leave Room Summary

**Right members panel (room info, owner, admins, 1,000-row virtualised members list) mounted on chat routes, plus a Radix AlertDialog leave flow landing on the catalog with "You left #name".**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-27T22:53:00Z
- **Completed:** 2026-11-27T22:56:30Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- RightPanel fetches `["members", chatId]`, shows Public/Private room, `Owner: name`, Admins (owner included) and `Members (N)`, sorted client-side by username, case-insensitively.
- Members render through react-virtuoso; a 1,000-member test renders fewer than 100 rows.
- AppLayout mounts the panel via `useMatch("/chats/:chatId")`; no right column on other routes.
- Members get [Leave room] with an AlertDialog (focus on Cancel); owner sees "You own this room and cannot leave it.".
- Confirm drives a mutation: failure keeps the dialog open with the server text; success drops the room from `["chat-list"]`, removes `["messages", id]` and `["members", id]`, navigates to /public-rooms with the notice.

## Task Commits

1. **Task 1: Right panel with room info, owner, admins and members list** - `af84237` (feat)
2. **Task 2: Leave room with confirmation and landing notice** - `f09e0a6` (feat)

## Files Created/Modified
- `frontend/src/components/RightPanel.tsx` - panel, members query, LeaveRoom dialog
- `frontend/src/components/RightPanel.test.tsx` - 10 tests (panel, layout mount, leave flow)
- `frontend/src/components/AppLayout.tsx` - right column on chat routes

## Decisions Made
- Sort with one `localeCompare` comparator over the full list, then filter Admins from it, so both lists share the order.
- `LeaveRoom` is a small component inside RightPanel.tsx so the mutation and dialog state get a non-null room name; it is not extracted to a shared dialog until Phase 3's second call site.
- Mutation checks (K020): dropping the sort fails the order test; filtering the owner out of Admins fails two tests; using `AlertDialog.Action` for confirm fails the failure-stays-open test.
- Rows use plain divs (Admins in a `ul`); Biome's `useSemanticElements` rejects `role="list"` on Virtuoso, and suppressions are not allowed.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## Known Stubs
None. The empty span before each username is the planned slot for Phase 4's presence glyph.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 16 can patch `["members", chatId]` from member events.
- Full frontend suite (99 tests), lint and build pass.

## Self-Check: PASSED

- FOUND: frontend/src/components/RightPanel.tsx, frontend/src/components/RightPanel.test.tsx
- FOUND commits: af84237, f09e0a6
