---
phase: 02-realtime-room-chat
plan: 08
subsystem: api
tags: [fastapi, sqlalchemy, postgres, keyset-pagination, history, members]

requires:
  - phase: 02-realtime-room-chat
    provides: chats, chat_members and rooms tables, policy.can_read_chat, message_service.send, chat_repository.next_seq
provides:
  - GET /api/v1/chats/ returning list[ChatListItem] {chat_id, kind, room} scoped by the caller's memberships
  - GET /api/v1/chats/{chat_id}/members returning list[Member] with the owner role computed from rooms.owner_id
  - GET /api/v1/chats/{chat_id}/messages keyset history with before_seq, after_seq and limit returning MessagePage {items, has_more}, ascending seq for every cursor
  - MessageRepository.get_page, ChatMemberRepository.list_chats_for_user and list_members
  - ChatService, ChatKind, ChatListItem, MessagePage
  - concurrency test proving gapless per-chat seq under 20 concurrent committing sends
affects: [02-13, 02-14, 02-15, 02-16, phase-08-seed]

actuals:
  tokens: 7050
  tasks: 2
  commits: 4
plan_head_before: 782a183b0f95f7a50a2a37c56cfc529dfe321777
plan_head_after: 655bd17ff6ee43eef1546c4ecf3c8fd6981bcb90

tech-stack:
  added: []
  patterns: [keyset page fetches limit+1 rows and derives has_more, descending fetch reversed so every page is ascending, role computed in SQL with case() against rooms.owner_id]

key-files:
  created:
    - backend/app/schemas/chat.py
    - backend/app/services/chat.py
    - backend/app/api/v1/endpoints/chats.py
    - backend/tests/test_api/test_chats.py
    - backend/tests/test_services/test_message.py
  modified:
    - backend/app/repositories/chat_member.py
    - backend/app/repositories/message.py
    - backend/app/schemas/message.py
    - backend/app/services/message.py
    - backend/app/api/v1/endpoints/messages.py
    - backend/app/api/v1/api.py
    - backend/tests/test_api/test_messages.py

key-decisions:
  - "Chat list and members list are unpaginated bare lists, a deliberate departure from the offset-list rule (RESEARCH Open Question 1, D-30)"
  - "History items are ascending seq for every cursor so every client merge sees one order (RESEARCH Open Question 4)"
  - "ChatKind is a StrEnum like RoomVisibility, matching the existing schema modules, instead of the plan's str, Enum"

requirements-completed: [MSG-06, MSG-08, MSG-10, UI-02]

coverage:
  - id: D1
    description: "Chat list returns every chat the caller belongs to as {chat_id, kind, room} with the owner object, and drops a room the caller left"
    requirement: UI-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_chat_list_holds_the_rooms_the_caller_belongs_to_with_room_objects"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_chat_list_drops_a_room_the_caller_left"
        status: pass
    human_judgment: false
  - id: D2
    description: "Members list with computed owner role, 403 for non-members, 404 for unknown chats, 401 without a cookie"
    requirement: UI-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_members_carry_the_computed_owner_role"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_members_of_a_chat_the_caller_is_not_in_answers_403"
        status: pass
    human_judgment: false
  - id: D3
    description: "Keyset history: newest page, backward paging, forward resync, empty page at the last seq, ascending order, 422 on conflicting or out-of-range params, access errors"
    requirement: MSG-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_newest_page_and_backward_paging_walk_the_whole_history"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_after_seq_pages_forward_in_ascending_order"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_after_the_last_seq_the_page_is_empty"
        status: pass
    human_judgment: false
  - id: D4
    description: "Offline catch-up and late joiner read the full history; a deleted author leaves the text with author_id and author null"
    requirement: MSG-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_a_member_without_a_socket_reads_the_messages_it_missed_once"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_a_late_joiner_reads_the_history_from_the_first_message"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_a_message_keeps_its_text_when_its_author_is_deleted"
        status: pass
    human_judgment: false
  - id: D5
    description: "20 concurrent sends in separate committing transactions get seqs 1..20 and chats.last_seq 20"
    requirement: MSG-10
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_message.py#test_concurrent_sends_get_gapless_seqs"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 08: Chat List, Members and Keyset History Summary

**Chat list with full room objects, members with a SQL-computed owner role, and keyset message history with backward paging and forward `after_seq` resync, with gapless per-chat ordering proven under 20 concurrent sends**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-27T22:30:57Z
- **Completed:** 2026-11-27T22:33:40Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- `GET /api/v1/chats/` returns `{chat_id, kind, room}` per chat from one query scoped by `chat_members.user_id`, with the room owner eager-loaded
- `GET /api/v1/chats/{chat_id}/members` returns every member from one query; `case()` against `rooms.owner_id` yields the `owner` role
- `GET /api/v1/chats/{chat_id}/messages` pages by keyset on `(chat_id, seq)`, returns `{items, has_more}` in ascending seq for every cursor, 422 when both cursors are given
- Concurrency test on committing sessions proves seqs 1..20 and `last_seq` 20

## Task Commits

1. **Task 1: chat list and members** - `07755ff` (test), `458ce08` (feat)
2. **Task 2: keyset history and concurrent sends** - `61a136a` (test), `655bd17` (feat)

**Plan metadata:** committed with this SUMMARY (docs)

## Files Created/Modified
- `backend/app/repositories/chat_member.py` - `list_chats_for_user`, `list_members`
- `backend/app/repositories/message.py` - `get_page` keyset query
- `backend/app/schemas/chat.py` - `ChatKind`, `ChatListItem`
- `backend/app/schemas/message.py` - `MessagePage`
- `backend/app/services/chat.py` - `ChatService` with 404 and 403 checks
- `backend/app/services/message.py` - `history`
- `backend/app/api/v1/endpoints/chats.py`, `messages.py`, `api.py` - routes and registration
- `backend/tests/test_api/test_chats.py`, `test_messages.py`, `backend/tests/test_services/test_message.py` - tests

## Decisions Made
See key-decisions. Chat list and members stay unpaginated: the sidebar needs every room and a room holds at most about 1000 members.

## K020 mutation checks
- Dropped the user scope in `list_chats_for_user`: 2 chat list tests failed (red)
- Replaced the `case()` with the stored role: owner role tests failed (red)
- Replaced `next_seq` with `SELECT max(seq)+1`: the concurrency test failed with a duplicate-seq IntegrityError (red)
- Dropped the `after_seq` branch of `get_page`: the forward-paging and empty-page tests failed (red)
All four mutations were reverted; the full backend suite passes (252 tests), ruff and mypy are clean.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] ChatKind as StrEnum and an explicit `ChatKind(chat.kind)` conversion**
- **Found during:** Task 1
- **Issue:** The plan wrote `ChatKind(str, Enum)`; the repo's schema enums are `StrEnum`. mypy rejected passing the model's `str` kind to the enum field.
- **Fix:** `StrEnum`, and the endpoint builds `ChatKind(chat.kind)`
- **Files modified:** backend/app/schemas/chat.py, backend/app/api/v1/endpoints/chats.py
- **Committed in:** 458ce08

**2. [Plan wording] Concurrency fixture reuses `db_engine`**
- **Found during:** Task 2
- **Issue:** The plan asked for a module-local `AsyncEngine` on `database_url`. The session `db_engine` fixture is the same database and is never wrapped in the savepoint `db` fixture, so it satisfies the intent with no extra engine (K006).
- **Files modified:** backend/tests/test_services/test_message.py

**3. [Test shape] Late joiner and deleted author use bob instead of a third user**
- The late-joiner test uses bob (no carol fixture exists); the deleted-author test deletes bob because deleting alice would end the signed-in session. Behavior covered is the same.

---

**Total deviations:** 1 auto-fixed (1 blocking), 2 test-shape notes
**Impact on plan:** None on behavior or scope.

## Issues Encountered
None. EXPLAIN (ANALYZE, BUFFERS) on demo data (K029) was not run in this plan; the history query filters on `chat_id` and orders on `seq`, served by `uq_messages_chat_seq`, and the chat list is scoped by `ix_chat_members_user_id`. Phase 8 seed data is the place to check the plans.

## Known Stubs
None.

## Threat Flags
None. T-02-24 (`can_read_chat` before every read, list scoped by session user), T-02-25 (limit 1..100, `ge` cursors, keyset) and T-02-26 (row-lock sequencing with a concurrency test) are mitigated as planned.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Plans 13 to 16 can consume `after_seq` resync, ascending `MessagePage` and the chat list with room objects. Plan 09 onward is unblocked.

## Self-Check: PASSED
- Created files exist: chat.py (schema, service, endpoint), test_chats.py, test_message.py
- Commits 07755ff, 458ce08, 61a136a, 655bd17 are ancestors of HEAD

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*
