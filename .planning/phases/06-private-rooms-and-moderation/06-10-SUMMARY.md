---
phase: 06-private-rooms-and-moderation
plan: 10
subsystem: frontend
tags: [react, tanstack-query, websocket, invitations, private-rooms]
requires:
  - phase: 06-private-rooms-and-moderation
    provides: "plans 05 and 06 invitation routes and events; plan 08 generated types; plan 09 DATE_TIME"
provides:
  - "useInvitations(): the one [\"invitations\"] query behind the page and the menu count"
  - "invitation.created and invitation.deleted cache patches, refetch on socket open"
  - "Private Rooms menu link with the pending count"
  - "PrivateRoomsPage at /private-rooms: Pending invitations with Accept and Decline, Your private rooms"
affects: [06-11]
actuals:
  tokens: 4190
  tasks: 2
  commits: 3
plan_head_before: 349fefffd8ed5cc96a35783c9377aa593b3da59b
plan_head_after: 42dfe46a35ababcf932e3ac3a835c7bef9a6c5b3
tech-stack:
  added: []
  patterns:
    - "one query key patched by events and invalidated on reconnect"
    - "per-row refusal read from mutation.variables of two sibling mutations"
key-files:
  created:
    - frontend/src/chats/useInvitations.ts
    - frontend/src/pages/PrivateRoomsPage.tsx
    - frontend/src/pages/PrivateRoomsPage.test.tsx
  modified:
    - frontend/src/ws/events.ts
    - frontend/src/ws/socket.ts
    - frontend/src/components/AppLayout.tsx
    - frontend/src/App.tsx
    - frontend/src/ws/events.test.ts
    - frontend/src/ws/socket.test.ts
    - frontend/src/components/AppLayout.test.tsx
    - frontend/src/components/RightPanel.test.tsx
    - frontend/src/App.test.tsx
key-decisions:
  - "Menu count is the plain number of pending invitations, not the 99+ unread format"
  - "Invitations shown in server order; the placeholder for /private-rooms is removed, /contacts keeps its own"
requirements-completed:
  - ROOM-06
  - ROOM-05
  - UI-07
coverage:
  - id: D1
    description: "One invitations cache patched by invitation.created and invitation.deleted and refetched after a reconnect"
    requirement: ROOM-06
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#invitations"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts#on open also invalidates the invitations"
        status: pass
    human_judgment: false
  - id: D2
    description: "Top menu reads Private Rooms (n) while invitations are pending and follows the cache"
    requirement: ROOM-06
    verification:
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#AppLayout Private Rooms link"
        status: pass
    human_judgment: false
  - id: D3
    description: "Private Rooms page lists invitations with Accept and Decline and the user's private rooms with Open"
    requirement: ROOM-06
    verification:
      - kind: unit
        ref: "frontend/src/pages/PrivateRoomsPage.test.tsx"
        status: pass
      - kind: unit
        ref: "frontend/src/App.test.tsx#opens the Private Rooms page at /private-rooms"
        status: pass
    human_judgment: false
  - id: D4
    description: "Accept opens the room, Decline is immediate, refusals show under the row"
    requirement: ROOM-05
    verification:
      - kind: unit
        ref: "frontend/src/pages/PrivateRoomsPage.test.tsx#accepts, refreshes the chat list and opens the room"
        status: pass
    human_judgment: false
  - id: D5
    description: "Visual layout of the Private Rooms page in a browser"
    verification: []
    human_judgment: true
    rationale: "Layout adequacy is not asserted by jsdom tests"
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 06 Plan 10: Invitee side of invitations Summary

**One TanStack invitations cache patched live by WebSocket events and refetched on reconnect, feeding a "Private Rooms (n)" menu count and a Private Rooms page where the user accepts into the room, declines silently and opens their private rooms.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T16:55:40Z
- **Completed:** 2026-11-28T16:58:30Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- useInvitations key [\"invitations\"], staleTime Infinity; invitation.created replaces by chat_id, invitation.deleted removes by chat_id, both no-ops before the first load, no toast.
- resyncOpenChats invalidates invitations with the chat list on every socket open.
- Menu link "Private Rooms (n)" with the plain count; the sidebar group is untouched.
- PrivateRoomsPage: "#room, invited by user, YYYY-MM-DD HH:mm" rows with Accept and Decline; accept removes the row, refreshes the chat list and opens /chats/{id}; decline sends DELETE at once; refusals appear under the row; "Your private rooms" with Open, "No private rooms".
- Route /private-rooms renders the page; /contacts keeps its placeholder.

## Task Commits

1. **Task 1 RED:** `6591f29` (test) invitations cache, reconnect refetch and menu count tests
2. **Task 1 GREEN:** `49d2373` (feat) useInvitations, event cases, reconnect invalidation, menu count
3. **Task 2:** `42dfe46` (feat) PrivateRoomsPage, route, tests

## Files Created/Modified
- `frontend/src/chats/useInvitations.ts` - the one invitations query
- `frontend/src/pages/PrivateRoomsPage.tsx` - pending invitations and private rooms
- `frontend/src/ws/events.ts` - invitation.created and invitation.deleted cases
- `frontend/src/ws/socket.ts` - invitations invalidated in resyncOpenChats
- `frontend/src/components/AppLayout.tsx` - Private Rooms link count
- `frontend/src/App.tsx` - /private-rooms route
- Tests: events, socket, AppLayout, RightPanel (mock answers GET invitations), App, PrivateRoomsPage

## Decisions Made
- Plain count in the menu (D-19), server order for rows, placeholder removed (K011).
- Two sibling mutations (accept, decline) share one per-row refusal lookup by variables.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] App test heading query ambiguous**
- **Found during:** Task 2
- **Issue:** The sidebar group header is also a "Private Rooms" heading, so findByRole matched two nodes.
- **Fix:** The App test queries inside the main landmark.
- **Files modified:** frontend/src/App.test.tsx
- **Committed in:** 42dfe46

### TDD note
Task 2 tests and page were written together and committed once (no separate RED commit). Falsifiability was proven by mutation: removing the row removal on decline and the navigation on accept failed 2 of 8 page tests, restored afterwards (K020).

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Test-only fix; no scope change.

## Issues Encountered
None. Task 1 left src/App.test.tsx failing until Task 2 answered GET /api/v1/invitations/, as the plan sequenced.

## Known Stubs
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Plan 06-11 adds the inviter side (invite form, Invite user, Invitations tab) on the same ["invitations"] event stream. Full frontend suite (340 tests), lint and build pass.

## Self-Check: PASSED
