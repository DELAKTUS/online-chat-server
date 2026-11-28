---
phase: 03-message-actions-and-history
plan: 11
subsystem: ui
tags: [react-query, websocket, reconnect, history]
requires:
  - phase: 03-message-actions-and-history
    provides: patchMessage (plan 08), removeMessage and the deleted-seq record (plan 09), resyncOpenChats and the after_seq resync (Phase 2)
provides:
  - rereadMessages(queryClient, chatId, oldestSeq, newestSeq) and REREAD_LIMIT in chats/messages.ts
  - held-range re-read chained after the resync in socket.ts onopen
affects: []
actuals:
  tokens: 3415
  tasks: 2
  commits: 3
plan_head_before: 7c9308a982c12bcf8e6d8c3a082df5271a6877c3
plan_head_after: 41e47c6b5dae197b53ea4f2ae166a2828eac26af
tech-stack:
  added: []
  patterns: [explicit before_seq page loop over fixed cursors, per-chat module buffer of message.updated payloads replayed after the loop]
key-files:
  created:
    - frontend/src/chats/messages.test.ts
  modified:
    - frontend/src/chats/messages.ts
    - frontend/src/ws/socket.ts
    - frontend/src/ws/socket.test.ts
key-decisions:
  - "The re-read is an explicit page loop (limit 100, one request at a time) bounded to the held seq range, not a TanStack refetch"
  - "Only message.updated is buffered and replayed after the loop; deletes are already final through the deleted-seq record"
requirements-completed: [MSG-04, MSG-05, UI-05]
duration: 3 min
completed: 2026-11-28
status: complete
---

# Phase 03 Plan 11: Reconnect Re-read Summary

**After a reconnect and the after_seq resync, the open chat re-reads its previously held seq range through before_seq pages of 100, so missed edits and deletes show, with live deletes and edits winning over late pages**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T03:05:00Z
- **Completed:** 2026-11-28T03:08:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- rereadMessages walks from newestSeq down to oldestSeq, replacing held rows inside each page's range, dropping held rows the page lacks, never adding rows below oldestSeq and leaving hasOlder unchanged
- A delete received mid-request stays gone (deleted-seq filter) and an edit received mid-request wins over the older page (buffered replay)
- resyncOpenChats chains the re-read after the resync for chats holding rows; a failing re-read resets the query like a failing resync; unobserved chats are still removed (D-10); re-read never calls noteArrival (D-33)
- Scrolled-up view stays put through row removals via the existing anchor restore in MessageList (plan 09)

## Task Commits

1. **Task 1: Re-read the held range page by page** - `2b22e92` (test), `deecf0f` (feat)
2. **Task 2: Run the re-read after the resync on reconnect** - `41e47c6` (feat)

## Files Created/Modified
- `frontend/src/chats/messages.ts` - rereadMessages, REREAD_LIMIT, update buffer in patchMessage
- `frontend/src/chats/messages.test.ts` - range replace, held-range bound, one-at-a-time, delete and edit races, cache-removed stop, arrivals untouched
- `frontend/src/ws/socket.ts` - re-read chained after resync in resyncOpenChats
- `frontend/src/ws/socket.test.ts` - before_seq mock, re-read order, empty chat, failing re-read, unobserved chat gets no request

## Decisions Made
See key-decisions.

## TDD Gate Compliance
RED observed: with messages.ts reverted the new file failed 6 of 6 (`rereadMessages is not a function`). The test commit was made with the implementation already in the working tree, so the RED commit itself passes. Mutation proof (K020): removing the replay loop fails the edit test; removing the deleted filter fails the delete test; removing the chained re-read fails two socket tests.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Known Stubs
None

## Pending Human Check
Task 2's compose-stack human-check (two windows, stop and start backend, edit and delete in the other window, expect no jump and no pill) was not run; it needs docker compose and two browser sessions. It belongs to the end-of-phase UAT batch.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Last plan of phase 03; phase verification and the human-check batch remain.

## Self-Check: PASSED
- frontend/src/chats/messages.test.ts found; commits 2b22e92, deecf0f, 41e47c6 on HEAD; full frontend suite 211 passed, lint and build exit 0.

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*
