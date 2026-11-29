---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 10
subsystem: ui
tags: [react, tanstack-query, websocket, friend-requests, contacts]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: friend-request REST endpoints and friend_request.created/deleted events (plans 01-03), regenerated API schema inputs (plans 05-09)
provides:
  - /contacts routed page with the send form, Incoming requests and Outgoing requests
  - useFriendRequests and useRequestActions over one ["friend-requests"] cache
  - FriendRequestForm with an optional username prop for the member menu dialog
  - Contacts (N) menu label, friend_request event cases, reconnect refetch
affects: [07-11, 07-14, contacts, friends]

actuals:
  tokens: 10000
  tasks: 2
  commits: 3
plan_head_before: a27738aebc3a75119cee48a24d6e13353717d817
plan_head_after: 43509ee16b4189d87d0c30def195aac2835fa03e

tech-stack:
  added: []
  patterns:
    - "one requests query split client-side by recipient_id and sender_id feeds both lists and the menu count"
    - "crossing-request detection from the cached incoming list on a server refusal"

key-files:
  created:
    - frontend/src/pages/ContactsPage.tsx
    - frontend/src/pages/ContactsPage.test.tsx
    - frontend/src/contacts/friendRequests.ts
    - frontend/src/contacts/FriendRequestForm.tsx
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/App.tsx
    - frontend/src/App.test.tsx
    - frontend/src/components/AppLayout.tsx
    - frontend/src/components/AppLayout.test.tsx
    - frontend/src/components/RightPanel.test.tsx
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/ws/socket.ts
    - frontend/src/ws/socket.test.ts
  deleted:
    - frontend/src/pages/PlaceholderPage.tsx

key-decisions:
  - "Crossing request found by sender.username equal to the submitted name in the cache; the cache holds only the viewer's requests, so no recipient check is needed"
  - "A successful Accept or Decline from the form resets the send mutation so the stale refusal and buttons disappear"

patterns-established:
  - "Per-row refusal line keyed by mutation variables, as on PrivateRoomsPage"

requirements-completed: [FRND-02, FRND-04]

coverage:
  - id: D1
    description: "The Contacts page sends a friend request by username with optional text and shows the server's confirmation or refusal"
    requirement: FRND-02
    verification:
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage request form"
        status: pass
    human_judgment: false
  - id: D2
    description: "The recipient accepts or declines incoming requests and the sender cancels outgoing ones, live through friend_request events and a reconnect refetch"
    requirement: FRND-04
    verification:
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage incoming requests"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage outgoing requests"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#friend requests"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts#on open also invalidates the friend requests"
        status: pass
    human_judgment: false
  - id: D3
    description: "A crossing request is answered with Accept and Decline acting on the other side's request id, with no auto-accept"
    requirement: FRND-04
    verification:
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage crossing request"
        status: pass
    human_judgment: false
  - id: D4
    description: "The Contacts menu entry shows the pending incoming count in every tab"
    requirement: FRND-04
    verification:
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#AppLayout Contacts link"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 10: Contacts page with friend requests Summary

**/contacts page with the friend-request form, Incoming and Outgoing request lists, live count in the menu, crossing-request handling and a reconnect refetch, all on one TanStack Query cache**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-29T00:34:57Z
- **Completed:** 2026-11-29T00:38:30Z
- **Tasks:** 2
- **Files modified:** 16

## Accomplishments
- Tracer: a request typed on /contacts reaches the other user's page and menu count through the generated client, the WebSocket and the cache
- Accept, Decline and Cancel request act at once with a per-row refusal line and no confirmation dialog
- A 409 "bob has already sent you a friend request" offers Accept and Decline on bob's cached request id
- A socket reopen invalidates the friend requests so missed events never leave the lists stale
- Placeholder route and PlaceholderPage removed

## Task Commits

1. **Task 1: Tracer part 2, send a request from /contacts** - `e7f9d3c` (feat)
2. **Task 2: Outgoing requests, crossing request, reconnect refetch** - `c9106a5` (test, RED), `43509ee` (feat, GREEN)

**Plan metadata:** docs commit follows this summary

## Files Created/Modified
- `frontend/src/pages/ContactsPage.tsx` - form, Incoming requests, Outgoing requests
- `frontend/src/contacts/friendRequests.ts` - useFriendRequests and useRequestActions
- `frontend/src/contacts/FriendRequestForm.tsx` - send form with optional username prop and crossing buttons
- `frontend/src/components/AppLayout.tsx` - Contacts (N) label
- `frontend/src/ws/events.ts`, `frontend/src/ws/socket.ts` - event cases and reconnect invalidation
- `frontend/src/api/schema.d.ts` - regenerated with friends and user-bans endpoints

## Decisions Made
See key-decisions above; otherwise followed the plan.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added the friend-requests answer to existing fetch mocks**
- **Found during:** Task 1
- **Issue:** AppLayout now fetches /api/v1/friend-requests/, so the App, AppLayout and RightPanel tests that mock fetch threw "unexpected request"
- **Fix:** added the route to the three mocks
- **Files modified:** frontend/src/App.test.tsx, frontend/src/components/AppLayout.test.tsx, frontend/src/components/RightPanel.test.tsx
- **Committed in:** e7f9d3c

**2. [Rule 1 - Bug] Reworded one Task 1 test that Task 2 invalidated**
- **Found during:** Task 2
- **Issue:** the incoming-list test asserted that no outgoing username appears on the page; the Outgoing block now shows it
- **Fix:** assert that the outgoing row has no Accept button instead
- **Files modified:** frontend/src/pages/ContactsPage.test.tsx
- **Committed in:** 43509ee

---

**Total deviations:** 2 auto-fixed (1 blocking, 1 bug)
**Impact on plan:** none on scope.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Threat Flags
None. T-07-32 mitigated: request text and usernames render through React escaping; `grep -c dangerouslySetInnerHTML` on the page prints 0 and a test asserts `<b>hi</b>` stays text.

## Next Phase Readiness
Plan 11 adds the Friends and Banned users blocks to ContactsPage; plan 14 reuses FriendRequestForm with its username prop.

## Self-Check: PASSED

Files exist, commits e7f9d3c, c9106a5 and 43509ee are on the branch, full frontend suite (452 tests), biome and build pass.

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
