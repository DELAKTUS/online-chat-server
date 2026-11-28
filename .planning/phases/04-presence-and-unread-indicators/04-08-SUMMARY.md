---
phase: 04-presence-and-unread-indicators
plan: 08
subsystem: ui
tags: [react, zustand, tanstack-query, websocket, unread, visibility]
requires:
  - phase: 04-presence-and-unread-indicators
    provides: sendFrame and the read frame (plan 05), clearUnread and openChatId (plan 07)
provides:
  - ChatPage read effect that sends {type: read, read: {chat_id, seq}} when the open chat is visible and the socket is open
  - openChatId set while ChatPage shows a chat and cleared on unmount
affects: [04-09]
actuals:
  tokens: 2324
  tasks: 1
  commits: 2
plan_head_before: c7634fff6d8af911f4194e4af68f234e56277feb
plan_head_after: 2a8fe575844dba261f5d9cdf115759a6633004f2
tech-stack:
  added: []
  patterns:
    - "One effect keyed on newest cached seq, cursor, visibility and socket state drives every read"
key-files:
  created: []
  modified:
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx
key-decisions:
  - "Read is derived from the newest seq in the messages cache, so open, arrivals, resync after reconnect and own sends share one effect"
  - "The effect never reads scroll position; a reader scrolled up still reads every arrival"
requirements-completed: [NOTF-03]
coverage:
  - id: D1
    description: "Opening a chat sends one read with the newest seq and clears its cached count at once"
    requirement: NOTF-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#reads the newest seq once the first page has loaded and clears the count at once"
        status: pass
    human_judgment: false
  - id: D2
    description: "Arrivals while the open chat is visible are read at once and never show a count; hidden pages keep them unread until visible"
    requirement: NOTF-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#reads every arrival while visible and never shows a count"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#keeps arrivals unread while the page is hidden and reads once it is visible again"
        status: pass
    human_judgment: true
    rationale: "Page visibility and window minimising behave differently in real browsers than in jsdom"
  - id: D3
    description: "No read while the socket is down; the read goes out when it opens; no read when newest seq is not after the cursor"
    requirement: NOTF-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#sends no read while the socket is down and sends it when the socket opens"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#sends no read when the newest seq is not after the cursor"
        status: pass
    human_judgment: false
  - id: D4
    description: "openChatId follows the shown chat and clears on unmount"
    requirement: NOTF-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#records the shown chat as open and clears it on unmount"
        status: pass
    human_judgment: false
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 04 Plan 08: ChatPage read state Summary

**ChatPage marks the open chat read through one effect on newest cached seq, visibility and socket state, sending the read frame and clearing the cached count first.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T14:09:30Z
- **Completed:** 2026-11-28T14:12:30Z
- **Tasks:** 1
- **Files modified:** 2

## Accomplishments
- Read effect: when visible, socket open and newest seq is after the cached cursor, calls `clearUnread` then `sendFrame({type: "read", ...})`.
- `visibilitychange` listener drives a `visible` state; hidden pages keep arrivals unread and read once visible again.
- `openChatId` is set per chat and cleared on unmount, so `countUnreadArrival` skips the open visible chat.
- Six new tests with the socket module mocked; full frontend suite (274 tests), lint and build pass.

## Task Commits

1. **Task 1: Read on open, on arrival while visible, on becoming visible and after reconnect**
   - RED `d71a397` (test)
   - GREEN `2a8fe57` (feat)

**Plan metadata:** docs commit (complete plan)

## Files Created/Modified
- `frontend/src/pages/ChatPage.tsx` - chat/cursor lookup, visibility state, openChatId effect, read effect
- `frontend/src/pages/ChatPage.test.tsx` - socket mock, read-state tests, fixtures with read cursor

## Decisions Made
- Gating on socket state keeps the cache honest: no count is cleared for a frame the socket would drop; the refreshed chat list after reconnect re-runs the effect.

## Deviations from Plan

None - plan executed exactly as written. The hidden-page test uses seq 4 as the arriving message instead of 5.

## Issues Encountered
None

## Known Stubs
None

## Threat Flags
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Human check pending at phase verification: hidden-tab and minimised-window behaviour on the compose stack (plan 08 human-check).
- Ready for 04-09.

## TDD Gate Compliance
RED `d71a397` (5 of 6 new tests failed on the missing read, openChatId and cleared count; the sixth, no read at equal cursor, passed on the unchanged page) then GREEN `2a8fe57`.

## Self-Check: PASSED
- FOUND: frontend/src/pages/ChatPage.tsx, frontend/src/pages/ChatPage.test.tsx
- FOUND commits: d71a397, 2a8fe57

---
*Phase: 04-presence-and-unread-indicators*
*Completed: 2026-11-28*
