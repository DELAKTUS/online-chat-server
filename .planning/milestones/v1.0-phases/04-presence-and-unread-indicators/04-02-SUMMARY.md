---
phase: 04-presence-and-unread-indicators
plan: 02
subsystem: realtime
tags: [websocket, fastapi, sqlalchemy, unread, postgres-lateral]

requires:
  - phase: 04-presence-and-unread-indicators
    provides: Activity-aware ws.py frame loop and the widened ClientMessage union (plan 01)
provides:
  - read client frame and read_state.updated server event with absolute last_read_seq and unread_count
  - ChatService.mark_read (forward-only, clamped cursor, count after the UPDATE, publish after commit to user:{id})
  - ChatMemberRepository.advance_read_cursor, count_unread, UNREAD_CAP and the shared capped-unread LATERAL
  - last_read_seq and unread_count on every GET /api/v1/chats/ item, from one statement
affects: [04-04 query plan check, 04-07 SPA unread state, 04-08 unread badges, 04-09 title count]

actuals:
  tokens: 6400
  tasks: 2
  commits: 2
plan_head_before: eaf5a6849e94d601b4030a588b09f49d0ffc9fcc
plan_head_after: b564c21c188af3048ef43a070d43cdf7bc61e591

tech-stack:
  added: []
  patterns:
    - "Forward-only cursor: the condition lives in the UPDATE WHERE, no returned row means no move"
    - "One LATERAL count with LIMIT cap, defined once and used by the single-chat count and the chat list"

key-files:
  created:
    - backend/tests/test_realtime/test_read.py
    - backend/tests/test_services/test_chat.py
    - backend/tests/test_repositories/test_chat_member.py
  modified:
    - backend/app/schemas/events.py
    - backend/app/realtime/ws.py
    - backend/app/repositories/chat_member.py
    - backend/app/services/chat.py
    - backend/app/schemas/chat.py
    - backend/app/api/v1/endpoints/chats.py
    - backend/tests/conftest.py
    - backend/tests/test_openapi.py
    - backend/tests/test_api/test_chats.py

key-decisions:
  - "unread_count is a separate statement after the cursor UPDATE in the same transaction (K023)"
  - "Author-less messages count as unread through IS DISTINCT FROM; the reader's own messages do not"
  - "A shared add_message conftest fixture seeds messages for the three new test files instead of three local copies"

requirements-completed: [NOTF-01, NOTF-03, NOTF-04]

coverage:
  - id: D1
    description: "A read frame moves the member's cursor forward to min(seq, last_seq) and every tab of that user gets read_state.updated; other users get nothing"
    requirement: NOTF-03
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_read.py#test_read_moves_the_cursor_and_reaches_every_tab_of_the_reader_only"
        status: pass
      - kind: integration
        ref: "backend/tests/test_realtime/test_read.py#test_read_stops_at_the_last_seq_and_an_older_read_does_nothing"
        status: pass
    human_judgment: false
  - id: D2
    description: "A read for a chat the sender is not in, or a malformed read frame, is ignored and the socket stays open"
    requirement: NOTF-03
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_read.py#test_read_for_a_chat_the_sender_is_not_in_is_ignored"
        status: pass
      - kind: integration
        ref: "backend/tests/test_realtime/test_read.py#test_malformed_read_frames_are_ignored_and_the_socket_stays_open"
        status: pass
    human_judgment: false
  - id: D3
    description: "mark_read counts after the cursor UPDATE, publishes only after the commit, and publishes nothing for a no-op or a non-member"
    requirement: NOTF-03
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_chat.py"
        status: pass
    human_judgment: false
  - id: D4
    description: "The chat list returns last_read_seq and a capped unread_count per chat from one statement; own messages excluded, author-less included, deleted gone, multi-byte counts as one, joiners start at 0"
    requirement: NOTF-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py"
        status: pass
      - kind: integration
        ref: "backend/tests/test_repositories/test_chat_member.py#test_the_chat_list_with_cursor_and_count_is_one_statement"
        status: pass
    human_judgment: false
  - id: D5
    description: "The per-chat counts are the data NOTF-04's tab title adds up"
    requirement: NOTF-04
    verification: []
    human_judgment: true
    rationale: "The title sum is built client-side in a later plan; this plan only supplies the per-chat counts"

duration: 6min
completed: 2026-11-28
status: complete
---

# Phase 4 Plan 02: Read cursor and unread counts Summary

**read frame advances a forward-only, last_seq-clamped cursor and fans read_state.updated to every tab of the reader; the chat list carries last_read_seq and a capped unread_count from one LATERAL statement**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-28T13:47:30Z
- **Completed:** 2026-11-28T13:53:30Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- `read` frame handled inline in the socket loop: topic guard, then `ChatService.mark_read` in its own short session
- Cursor UPDATE carries the forward-only condition and the last_seq clamp; a no-op read skips the count, commit and publish
- `read_state.updated` goes only to `user:{id}` of the reader after the commit
- One capped LATERAL (`UNREAD_CAP = 100`) shared by `count_unread` and `list_chats_for_user`
- Whole backend suite: 373 passed; ruff and mypy clean

## Task Commits

1. **Task 1: read frame moves the cursor and every tab gets read_state.updated** - `49a57b2` (feat)
2. **Task 2: chat list carries last_read_seq and a capped unread_count** - `b564c21` (feat)

## Files Created/Modified
- `backend/app/schemas/events.py` - ReadState, ReadStateUpdated, ReadTarget, Read; ClientMessage widened
- `backend/app/realtime/ws.py` - Read branch in the frame loop
- `backend/app/repositories/chat_member.py` - UNREAD_CAP, unread LATERAL, advance_read_cursor, count_unread, list_chats_for_user 4-tuple
- `backend/app/services/chat.py` - mark_read, list_for_user return type
- `backend/app/schemas/chat.py`, `backend/app/api/v1/endpoints/chats.py` - the two new ChatListItem fields
- `backend/tests/conftest.py` - add_message fixture
- `backend/tests/test_realtime/test_read.py`, `test_services/test_chat.py`, `test_repositories/test_chat_member.py`, `test_api/test_chats.py`, `test_openapi.py` - behaviour coverage

## Decisions Made
- Count in a separate statement after the UPDATE (K023); proven by a mutation that swaps the two calls, which fails the ordering test and the author-less test.
- `is_distinct_from` keeps author-less rows; replacing it with `!=` fails the author-less API and service tests (mutation run).
- No client-side read coalescing; the server skips no-op reads. Phase 8 measures read traffic.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Shared add_message fixture in conftest.py**
- **Found during:** Task 1
- **Issue:** Three new test files each need to seed messages by chosen author (including none); `conftest.py` is not in the plan's file list
- **Fix:** One `add_message` fixture instead of three copies
- **Files modified:** backend/tests/conftest.py
- **Verification:** all new tests use it and pass
- **Committed in:** 49a57b2

**2. [Rule 1 - Bug in plan test design] Silence probe cannot prove a read frame finished**
- **Found during:** Task 1
- **Issue:** The probe frame is queued directly and overtakes a still-running read, so the test touched the shared test session concurrently with the socket task
- **Fix:** the older-read test sends a second read for another chat and waits for that frame; frames run in order, so it proves the first read produced nothing
- **Files modified:** backend/tests/test_realtime/test_read.py
- **Committed in:** 49a57b2

**3. [Mutation proof variant]** The K023 mutation swapped count and UPDATE order instead of merging them into one CTE; it exercises the same ordering assertion.

---

**Total deviations:** 2 auto-fixed (1 blocking, 1 test design), 1 proof variant
**Impact on plan:** none on behaviour or scope.

## Issues Encountered
None beyond the deviations above.

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Threat Flags
None - the read frame, read_state.updated and chat list counts are the surfaces in the plan's threat model (T-04-05 to T-04-09).

## Next Phase Readiness
- Wire shapes are fixed for the client plans: `{type: read, read: {chat_id, seq}}`, `{type: read_state.updated, read_state: {chat_id, last_read_seq, unread_count}}`, ChatListItem.last_read_seq and unread_count.
- Plan 04 still owes the EXPLAIN (ANALYZE, BUFFERS) check of the chat list query (K029 rule 3).

## Self-Check: PASSED
