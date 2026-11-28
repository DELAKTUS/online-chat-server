---
phase: 04-presence-and-unread-indicators
plan: 07
subsystem: ui
tags: [unread, tanstack-query, zustand, websocket, vitest]

requires:
  - phase: 04-presence-and-unread-indicators
    provides: chat-list last_read_seq and unread_count, MessageRef, ReadState and the read_state.updated event (plan 05)
provides:
  - chats/unread.ts cache patchers countUnreadArrival, countUnreadRemoval, applyReadState, clearUnread, plus UNREAD_CAP and formatCount
  - openChatId and setOpenChatId in the chat store
  - message.created, message.deleted and read_state.updated move the cached counts in every tab
affects: [04-08, 04-09]

actuals:
  tokens: 3100
  tasks: 2
  commits: 4
plan_head_before: 3cadacc284ca3dbb89fdd00c0a04b43b8471122c
plan_head_after: 1e31ccb1c27bd9cf36d38c390875542f90bef6e8

tech-stack:
  added: []
  patterns:
    - "One private patchChat maps the [chat-list] entry; each exported patcher passes a pure transform"
    - "Open-and-visible check lives in countUnreadArrival via useChatStore.getState().openChatId and document.visibilityState"

key-files:
  created:
    - frontend/src/chats/unread.ts
    - frontend/src/chats/unread.test.ts
  modified:
    - frontend/src/state/chatStore.ts
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts

key-decisions:
  - "Counts stay in the chat-list cache next to the cursor; no second store"
  - "read_state.updated with a cursor below the cached one is ignored, so a stale event never brings a badge back"
  - "A capped count of 100 is neither raised nor lowered by events; the next chat-list refresh corrects it"

requirements-completed: [NOTF-01, NOTF-03, NOTF-04]

duration: 2min
completed: 2026-11-28
status: complete

coverage:
  - id: D1
    description: "Arrival, removal, read-state and clear patch rules on the cached chat list, including the open-and-visible, own-message, cursor and cap cases"
    requirement: NOTF-01
    verification:
      - kind: unit
        ref: "frontend/src/chats/unread.test.ts#countUnreadArrival, countUnreadRemoval, applyReadState, clearUnread"
        status: pass
    human_judgment: false
  - id: D2
    description: "formatCount shows 1, 99 and 99+ at the boundary"
    requirement: NOTF-04
    verification:
      - kind: unit
        ref: "frontend/src/chats/unread.test.ts#formatCount"
        status: pass
    human_judgment: false
  - id: D3
    description: "Server events move the counts in every tab and read_state.updated clears them across tabs"
    requirement: NOTF-03
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#unread counts"
        status: pass
    human_judgment: false
---

# Phase 04 Plan 07: Unread Count Patching Summary

**Chat-list unread counts move live from message.created, message.deleted and read_state.updated through cache patchers that respect the cursor, the 100 cap, own messages and the open visible chat.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-28T14:07:00Z
- **Completed:** 2026-11-28T14:09:30Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- `chats/unread.ts` holds the unread rules once: arrival, removal, absolute read-state apply with a stale-cursor guard, and local clear.
- `formatCount` caps display at "99+".
- `openChatId` in the chat store lets an arrival in the shown, visible chat skip the count.
- `handleServerEvent` wires the three events; message.updated leaves counts alone.

## Task Commits

1. **Task 1: Unread patch rules, display format, open-chat marker** - `ee28e64` (test), `5789bf9` (feat)
2. **Task 2: Server events move the counts** - `f3c3474` (test), `1e31ccb` (feat)

## Files Created/Modified
- `frontend/src/chats/unread.ts` - patchers, UNREAD_CAP, formatCount
- `frontend/src/chats/unread.test.ts` - patch rule and format tests
- `frontend/src/state/chatStore.ts` - openChatId, setOpenChatId
- `frontend/src/ws/events.ts` - calls the patchers, read_state.updated case
- `frontend/src/ws/events.test.ts` - fixture fields and unread event tests

## Decisions Made
- Counts live in the TanStack chat-list cache next to the cursor.
- Stale read_state.updated is ignored; a capped count waits for the next chat-list refresh.

## Deviations from Plan

None - plan executed exactly as written.

## TDD Gate Compliance

Both tasks followed test then feat. Task 1's RED run failed on the missing `./unread` module (import resolution), not on an assertion, so it is weaker than a planned-assertion RED. Task 2's RED failed on three count assertions as planned.

## Issues Encountered

None

## Known Stubs

None

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Plan 08 can call `clearUnread`, `setOpenChatId` and send the read; plan 09 can sum counts with `formatCount`.
- `npm --prefix frontend test` (268 tests), lint and build pass.

## Self-Check: PASSED

- unread.ts, unread.test.ts exist; commits ee28e64, 5789bf9, f3c3474, 1e31ccb are on HEAD.
