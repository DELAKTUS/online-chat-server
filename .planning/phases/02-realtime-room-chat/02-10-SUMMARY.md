---
phase: 02-realtime-room-chat
plan: 10
subsystem: frontend
tags: [react, radix-accordion, radix-dialog, tanstack-query, sidebar]
requires:
  - phase: 02-realtime-room-chat
    provides: "ChatListItem and RoomCreate generated types, /api/v1/chats/ and /api/v1/rooms/ endpoints"
provides:
  - "useChats(): the chat-list query, key [\"chat-list\"], never refetched on focus"
  - "Sidebar: Search, ROOMS accordion that compacts to the active room's group, CONTACTS, Create room"
  - "CreateRoomDialog: Radix Dialog posting /api/v1/rooms/ and opening the new room"
affects: [02-11, 02-12, 02-13, 02-14, 02-15]
actuals:
  tokens: 5000
  tasks: 2
  commits: 2
plan_head_before: 3da94a807f4686758d18204664c9663e2579a358
plan_head_after: 81ad653cc913b1fa2205529be9a5b110316a4f5f
commits: 2
tech-stack:
  added: []
  patterns:
    - "Chat list lives in one TanStack query, patched by setQueryData, sorted on render"
    - "Accordion open state is local, reset by an effect when the active room changes, overridden while a search query is active"
key-files:
  created:
    - frontend/src/chats/useChats.ts
    - frontend/src/components/Sidebar.tsx
    - frontend/src/components/Sidebar.test.tsx
    - frontend/src/components/CreateRoomDialog.tsx
    - frontend/src/components/CreateRoomDialog.test.tsx
  modified:
    - frontend/src/components/AppLayout.tsx
    - frontend/src/App.test.tsx
key-decisions:
  - "Created room is appended to the cached chat list only when the list is already loaded; an unloaded list is left to its own fetch"
requirements-completed: [UI-02, UI-03, ROOM-01]
duration: 3 min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 10: Sidebar and Create Room Summary

**Left column with a Radix-accordion ROOMS list that compacts to the active room's group, client-side search, and a Create room dialog that adds the room to the cached chat list and opens it**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-27T22:40:51Z
- **Completed:** 2026-11-27T22:44:00Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- `useChats` is the single chat-list query (`["chat-list"]`, `staleTime: Infinity`, no focus refetch) for later plans.
- Sidebar shows Search, ROOMS (Public Rooms, Private Rooms, alphabetical, case-insensitive), CONTACTS with "No contacts yet", and Create room; entering a room leaves only its group open, any group can be reopened, and a search forces every group with a match open.
- CreateRoomDialog lowercases the name as typed, posts the room, appends it to the list, opens `/chats/{chat_id}`, and shows "This room name is taken" or the 422 message under Name.

## Task Commits

1. **Task 1: Sidebar with the ROOMS accordion that compacts on room entry** - `975f950` (feat)
2. **Task 2: Create room dialog** - `81ad653` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `frontend/src/chats/useChats.ts` - chat-list query
- `frontend/src/components/Sidebar.tsx` - left column
- `frontend/src/components/Sidebar.test.tsx` - 5 tests: order, links, empty texts, compaction, search
- `frontend/src/components/CreateRoomDialog.tsx` - create dialog
- `frontend/src/components/CreateRoomDialog.test.tsx` - 7 tests: fields, lowercase, public and private post, 409, 422, pending
- `frontend/src/components/AppLayout.tsx` - renders Sidebar beside the outlet
- `frontend/src/App.test.tsx` - answers `/api/v1/chats/`; placeholder assertion scoped to `main`

## K020 mutation proofs
- Sidebar: emptying the active-group effect fails the compaction and search tests; removing the sort fails the order test; dropping the needle `toLowerCase()` fails the search test.
- CreateRoomDialog: removing the name lowercasing fails the case and post tests; removing the list append fails the post tests.
- Sources restored after each mutation; full suite (61 tests), lint and build pass; suite run 5 times with no flake.

## Decisions Made
- A created room is appended via `setQueryData` only when the list is cached; with no cache the updater returns `undefined`, so a partial list is never marked fresh under `staleTime: Infinity`.
- Group open state is a plain `useState` driven by an effect on the active chat id and its group, per the plan; search derives the open groups instead of writing to the state.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] App tests broke once AppLayout rendered the sidebar**
- **Found during:** Task 1
- **Issue:** `App.test.tsx` mock threw on `/api/v1/chats/`, and the "No contacts yet" placeholder assertion matched the sidebar text too.
- **Fix:** Mock answers `[]` for the chat list; the placeholder assertion reads the `main` landmark.
- **Files modified:** frontend/src/App.test.tsx
- **Committed in:** 975f950

**Total deviations:** 1 auto-fixed (1 blocking). **Impact:** test-only, no scope creep.

## Issues Encountered
- A path assertion in the create test raced the navigation commit once; it now uses `waitFor`.

## Known Stubs
None. CONTACTS shows "No contacts yet" by design until Phase 7 (D-28); a collapsed group shows only its header until Phase 4 unread counts (D-43).

## Threat Flags
None. Room names render as React text children only (T-02-30); client lowercasing is convenience, the server validates again (T-02-31).

## Next Phase Readiness
Later plans can read `useChats()` and patch `["chat-list"]`; the `/chats/:chatId` route is not defined yet (chat page plan).

## Self-Check: PASSED
- Files exist: useChats.ts, Sidebar.tsx, Sidebar.test.tsx, CreateRoomDialog.tsx, CreateRoomDialog.test.tsx
- Commits exist: 975f950, 81ad653
- `npm --prefix frontend test`, `run lint`, `run build` exit 0
