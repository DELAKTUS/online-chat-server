---
phase: 03-message-actions-and-history
plan: 03
subsystem: frontend
tags: [react-virtuoso, zustand, infinite-scroll, new-messages-pill]
requires:
  - phase: 02-realtime-room-chat
    provides: MessageList, messages cache, chat store, message.created event handling
provides:
  - scroll-up paging of older history through startReached with a fixed-height status row
  - follow-at-bottom (32 px) with forced follow after an own send
  - per-chat arrivals counter and the "New messages (N) ↓" pill
affects: [03-04 and later plans touching MessageList, Phase 4 read markers]
actuals:
  tokens: 3906
  tasks: 2
  commits: 4
plan_head_before: a6c2266e5d83da1e6b3648f53ea6843005dfc323
plan_head_after: c577e3701c67c3a78b76e1559ae2400eeb3f4779
tech-stack:
  added: []
  patterns:
    - view state (at-bottom flag, pill baseline) derived during render, never written to read state
    - arrivals counted from the WebSocket event only, so merges from resync and POST answers stay out of the count
key-files:
  created: []
  modified:
    - frontend/src/components/MessageList.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/state/chatStore.ts
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
key-decisions:
  - "At the bottom means within 32 px (AT_BOTTOM_PX), not the 4 px default"
  - "The pill counts message.created events through arrivals[chatId], not row diffs"
  - "The Phase 2 Load older button is removed with no fallback (K011)"
requirements-completed:
  - MSG-07
  - UI-05
coverage:
  - id: D1
    description: "Reaching the top pages in the next older 50 with before_seq, one request at a time, ending at has_more false, with a Retry after a failure"
    requirement: MSG-07
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#older history"
        status: pass
    human_judgment: false
  - id: D2
    description: "Fixed-height top row: Loading older messages…, Couldn't load older messages. with Retry, Beginning of #room"
    requirement: MSG-07
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#older history"
        status: pass
    human_judgment: true
    rationale: "Constant row height under real layout is not measurable in jsdom"
  - id: D3
    description: "message.created raises the per-chat arrivals counter; resync and direct merges do not"
    requirement: UI-05
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#handleServerEvent"
        status: pass
    human_judgment: false
  - id: D4
    description: "View stays put while scrolled up, follows at the bottom, always follows an own send; pill floats over the list bottom and jumps down"
    requirement: UI-05
    verification: []
    human_judgment: true
    rationale: "Scroll movement cannot be measured in jsdom; plan task 2 human-check on the compose stack covers it"
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 3 Plan 03: Scroll-up history paging and new-messages pill Summary

**react-virtuoso `startReached` paging with a fixed-height status row, 32 px follow-at-bottom with forced follow on an own send, and a "New messages (N) ↓" pill driven by a per-chat arrivals counter fed only by `message.created`**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T02:34:23Z
- **Completed:** 2026-11-28T02:36:40Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- The Phase 2 Load older button is gone; reaching the top loads the next older page, one request in flight, no automatic retry after a failure, stop at `has_more` false.
- The top row is one `h-8` row in every state: loading, failed with Retry, Beginning of #room (Beginning of conversation when no room object).
- `MessageList` follows new messages only within 32 px of the bottom, always after an own send, and shows the pill while scrolled up. No scroll handler touches read state.

## Task Commits

1. **Task 1: older history on scroll-up** - `60249ac` (test), `21209e2` (feat)
2. **Task 2: follow rule and arrivals pill** - `5e0580c` (test), `c577e37` (feat)

## Files Created/Modified

- `frontend/src/components/MessageList.tsx` - HistoryRow, startReached, followOutput callback, atBottomStateChange, pill
- `frontend/src/pages/ChatPage.tsx` - passes the `beginning` label
- `frontend/src/state/chatStore.ts` - `arrivals` and `noteArrival`
- `frontend/src/ws/events.ts` - `message.created` calls `noteArrival` after the merge
- `frontend/src/pages/ChatPage.test.tsx`, `frontend/src/ws/events.test.ts` - older-history, empty-room and arrivals tests

## Decisions Made

- 32 px at-bottom threshold (plan discretion).
- Own-send force flag is a ref set during render when this tab's pending list grows and cleared in the next `followOutput` call.
- Pill baseline is render-derived state that follows `arrivals` while at the bottom, so a chat switch (list keyed by chat) starts at 0.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None

## Known Stubs

None

## Human Check Pending

Plan task 2 `<human-check>` (two windows on the compose stack: pill count, click-to-bottom, own-send follow, follow at bottom, no pill after a reconnect resync) was not run by the executor; it belongs to the end-of-phase human verification.

## Verification

- `npm --prefix frontend test`: 15 files, 140 tests passed
- `npm --prefix frontend run lint` and `run build`: exit 0
- Built bundle contains every label checked by the verify loop

## Next Phase Readiness

Ready for 03-04.

## Self-Check: PASSED

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*
