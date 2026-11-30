---
phase: 02-realtime-room-chat
plan: 16
subsystem: ui
tags: [websocket, react, zustand, tanstack-query, reconnect]
requires:
  - phase: 02-realtime-room-chat
    provides: generated ServerEvent union, mergeIntoCache and resyncMessages, chat-list and members caches, useChatStore
provides:
  - handleServerEvent routing message.created, member.joined, member.left and membership.revoked into the query caches
  - startSocket and stopSocket: one WebSocket per tab with backoff reconnect, online and visible retry, 4401 stop, resync on open
  - useChatStore status and revoked notices
  - FakeWebSocket global stub for jsdom tests
affects: [02-17, 02-18, 06-moderation]
actuals:
  tokens: 6000
  tasks: 2
  commits: 2
plan_head_before: 81249d861f3f253d3ceae2122a9d054234a22b87
plan_head_after: cbebf122fbef4d127dc9e0a238f25742b943fb5e
tech-stack:
  added: []
  patterns: ["module singleton socket outside React; every path converges on the after_seq resync", "server events patch caches only when the key is already cached"]
key-files:
  created: [frontend/src/ws/events.ts, frontend/src/ws/events.test.ts, frontend/src/ws/socket.ts, frontend/src/ws/socket.test.ts]
  modified: [frontend/src/state/chatStore.ts, frontend/src/components/AppLayout.tsx, frontend/src/pages/ChatPage.tsx, frontend/src/pages/ChatPage.test.tsx, frontend/src/App.test.tsx, frontend/src/test-setup.ts]
key-decisions:
  - "Backoff is min(30 s, 0.5 s x 2^n) x random(0.5..1); attempts reset on open"
  - "Socket state lives in a module-level session object; stopSocket detaches the socket handlers before closing so a stale close never schedules a reconnect"
  - "FakeWebSocket is exported from test-setup.ts; stopSocket is called in the afterEach of the two test files that start a socket, because importing the socket module from test-setup would create the API client before fetch is stubbed"
requirements-completed: [MSG-09, MSG-10, SESS-02, ROOM-07, UI-08]
coverage:
  - id: D1
    description: "Server events patch the caches: message.created merges once, member.joined and member.left patch the members list, own member.joined refreshes the chat list"
    requirement: MSG-09
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#handleServerEvent"
        status: pass
    human_judgment: false
  - id: D2
    description: "membership.revoked drops the room from the list and its caches; the open tab lands on /public-rooms with the recorded notice"
    requirement: ROOM-07
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#drops a revoked room everywhere and records the notice"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#lands with the recorded notice when the room was revoked by an event"
        status: pass
    human_judgment: false
  - id: D3
    description: "Reconnect with exponential backoff, online retry, /users/me check, resync on open (after_seq for observed chats, drop for unobserved, members refetch)"
    requirement: MSG-10
    verification:
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts#startSocket"
        status: pass
    human_judgment: false
  - id: D4
    description: "Close 4401 or 401 on the pre-reconnect check loads /login?session=ended; sign out stops the socket first"
    requirement: SESS-02
    verification:
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts#stops and loads the sign-in page when the session is gone (close 4401)"
        status: pass
      - kind: unit
        ref: "frontend/src/App.test.tsx#opens one socket for the signed-in user and closes it before the logout request"
        status: pass
    human_judgment: false
  - id: D5
    description: "Reconnecting bar above the composer while the composer stays enabled; live behaviour across two browsers"
    requirement: UI-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#shows a reconnecting bar above the composer while the socket is down"
        status: pass
    human_judgment: true
    rationale: "Two-browser live delivery and reconnect after a real network drop are the manual checks 1 to 7 in 02-VALIDATION.md"
duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 16: Live Socket and Cache Events Summary

**One WebSocket per tab that patches the query caches from server events, reconnects with jittered exponential backoff and an after_seq resync, and stops on session end or sign-out**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-27T23:03:00Z
- **Completed:** 2026-11-27T23:07:30Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- handleServerEvent applies message.created through mergeIntoCache (deduped by seq, pending reconciled), patches the members list, refreshes the chat list on the user's own join, and on membership.revoked removes the room and its caches and records "You left #name"
- ChatPage lands on /public-rooms with the recorded notice, else "You no longer have access to this room"
- startSocket and stopSocket: idempotent singleton, ws URL from the page origin, backoff capped at 30 s with jitter, immediate retry on the online and visible events, GET /api/v1/users/me before every reconnect
- On open: chat list invalidated, observed chats resynced with after_seq, unobserved message caches removed, members invalidated
- Close 4401 or a 401 from the check ends the session via /login?session=ended; Sign out stops the socket before POST /api/v1/auth/logout
- "Reconnecting…" bar above the composer, composer stays enabled

## Task Commits

1. **Task 1: Server events patch the caches; lost access lands with the notice** - `da57ac0` (feat)
2. **Task 2: One socket per tab with reconnect, resync, 4401 stop, sign-out first** - `cbebf12` (feat)

**Plan metadata:** docs commit (complete plan)

## Files Created/Modified
- `frontend/src/ws/events.ts` - event router over the generated ServerEvent union
- `frontend/src/ws/socket.ts` - startSocket and stopSocket
- `frontend/src/state/chatStore.ts` - status and revoked notices
- `frontend/src/components/AppLayout.tsx` - starts the socket for the signed-in user, stops it before logout
- `frontend/src/pages/ChatPage.tsx` - recorded landing notice, Reconnecting bar
- `frontend/src/test-setup.ts` - FakeWebSocket global stub
- tests: events.test.ts, socket.test.ts, ChatPage.test.tsx, App.test.tsx

## Decisions Made
See key-decisions.

## K020 Mutations
- Skip the dedupe in mergeMessages: duplicate-event test red
- Skip removeQueries for messages or members: revoked-room test red (each)
- Drop the revoked notice fallback chain: recorded-notice landing test red
- Remove the handler detach in stopSocket: stop test red
- Remove the 4401 branch: session-ended test red
- Remove the active resync call or the unobserved removal: on-open test red (each)
- Remove stopSocket before logout: App sign-out test red
- Remove the Reconnecting bar: ChatPage bar test red

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] stopSocket not called from test-setup**
- **Found during:** Task 2
- **Issue:** Importing the socket module from test-setup created the API client before fetch was stubbed, so every fetch in the socket tests hit the real one
- **Fix:** stopSocket is called in the afterEach of socket.test.ts and App.test.tsx instead
- **Files modified:** frontend/src/test-setup.ts, frontend/src/ws/socket.test.ts, frontend/src/App.test.tsx

**2. Reconnecting bar test lives in ChatPage.test.tsx** (not in Task 2's file list), next to the other ChatPage rendering tests.

TDD note: tests and implementation were committed together per task (as in plans 02-13 to 02-15); falsifiability is proven by the K020 mutations above.

**Total deviations:** 1 auto-fixed (Rule 3), 1 file-placement note. **Impact:** none on behaviour.

## Issues Encountered
None

## Known Stubs
None

## Known Edge
If POST /api/v1/auth/logout fails, the socket has already been stopped and the tab stays signed in without live updates until reload. The plan prescribes stopSocket before the request; not changed.

## Threat Flags
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Client half of live delivery done; manual checks 1 to 7 in 02-VALIDATION.md need `docker compose up --build` in two browsers

## Self-Check: PASSED
Created files and both task commits found; acceptance greps pass; frontend suite 131 passed, biome and build clean.

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*
