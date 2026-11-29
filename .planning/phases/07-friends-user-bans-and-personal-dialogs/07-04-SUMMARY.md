---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 04
subsystem: api
tags: [fastapi, sqlalchemy, lateral-join, react, typescript]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: messaging_allowed_clause, befriend test helper, dialog chats created on accept
provides:
  - GET /api/v1/chats/ rows for dialogs with partner_id, partner and can_post, from one statement
  - ChatMemberRepository.list_chats_for_user returning (Chat, Room | None, last_read_seq, unread_count, partner, can_post)
  - SPA that builds and opens /chats/{id} for a room-less dialog row
affects: [07-05 dialog posting rules, 07-11 Contacts page, 07-12 sidebar contacts, 07-15 K029 EXPLAIN gate]

actuals:
  tokens: 4703
  tasks: 2
  commits: 2
plan_head_before: 73097e2e25f5802540ea90120612659ead4b5c9d
plan_head_after: b6f24761a6d94107ce46f3454db206100f16b96c

tech-stack:
  added: []
  patterns:
    - "Partner found with a correlated LEFT JOIN LATERAL ... LIMIT 1 on chat_members, only for dm rows"
    - "can_post computed in SQL from messaging_allowed_clause, no stored flag"

key-files:
  created: []
  modified:
    - backend/app/repositories/chat_member.py
    - backend/app/repositories/friendship.py
    - backend/app/schemas/chat.py
    - backend/app/services/chat.py
    - backend/app/api/v1/endpoints/chats.py
    - backend/tests/test_api/test_chats.py
    - backend/tests/test_repositories/test_chat_member.py
    - frontend/src/api/schema.d.ts
    - frontend/src/chats/useChats.ts
    - frontend/src/chats/unread.test.ts
    - frontend/src/components/Sidebar.tsx
    - frontend/src/components/CreateRoomDialog.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx

key-decisions:
  - "Dialog fields ride on the existing chat-list row; no friends endpoint exists"
  - "can_post of a room row is true; a dialog row is writable only while the partner exists and messaging_allowed_clause holds"
  - "sortedRooms is a typed guard returning RoomChat, so room readers need no casts"

requirements-completed: [FRND-01, NOTF-02, MSG-02]

coverage:
  - id: D1
    description: "Chat list returns dialog rows with partner and can_post from one SELECT; rooms keep partner fields null and can_post true"
    requirement: FRND-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_a_dialog_row_names_the_partner_and_is_writable_for_both_friends"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_every_row_is_one_variant"
        status: pass
      - kind: integration
        ref: "backend/tests/test_repositories/test_chat_member.py#test_the_chat_list_with_cursor_and_count_is_one_statement"
        status: pass
    human_judgment: false
  - id: D2
    description: "can_post turns false after an unfriend or a ban in either direction, and for a dialog whose partner row is gone"
    requirement: FRND-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_an_unfriend_turns_can_post_off_for_both_and_keeps_the_partner"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_a_ban_in_either_direction_turns_can_post_off_for_both"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_a_dialog_whose_partner_is_gone_has_no_partner_and_cannot_be_posted_to"
        status: pass
    human_judgment: false
  - id: D3
    description: "Dialog unread_count counts the partner's messages above the cursor"
    requirement: NOTF-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_chats.py#test_a_dialog_row_counts_only_the_partners_unread_messages"
        status: pass
    human_judgment: false
  - id: D4
    description: "A dialog URL opens the dialog in the SPA instead of redirecting to the catalog"
    requirement: MSG-02
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#opens a dialog chat that has no room instead of leaving for the catalog"
        status: pass
    human_judgment: false

duration: 5min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 04: Dialogs in the chat list Summary

**One chat-list query now returns dialog rows with the partner and a SQL-computed can_post beside the rooms, and the SPA builds against the nullable room and opens dialog URLs.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-29T00:05:00Z
- **Completed:** 2026-11-29T00:10:00Z
- **Tasks:** 2
- **Files modified:** 14

## Accomplishments
- `list_chats_for_user` outer-joins rooms, finds the partner with a correlated lateral `LIMIT 1` on `chat_members` (dm rows only) and computes `can_post` from `messaging_allowed_clause`; still one SELECT
- `ChatListItem` has nullable `room`, `partner_id`, `partner` and `can_post`; the endpoint builds both variants
- `schema.d.ts` regenerated; `sortedRooms` is a typed guard (`RoomChat`); `ChatPage` `inList` depends on the chat, not the room

## Task Commits

1. **Task 1: Dialog rows in the chat list with partner and can_post from one query** - `3fe2a3e` (feat)
2. **Task 2: The SPA accepts chat rows without a room and opens dialogs** - `b6f2476` (feat)

## Files Created/Modified
- `backend/app/repositories/chat_member.py` - partner lateral, outer room join, can_post column
- `backend/app/repositories/friendship.py` - `messaging_allowed_clause` accepts ORM attributes
- `backend/app/schemas/chat.py`, `backend/app/services/chat.py`, `backend/app/api/v1/endpoints/chats.py` - widened item and builder
- `backend/tests/test_api/test_chats.py`, `backend/tests/test_repositories/test_chat_member.py` - dialog, can_post, partner-gone and one-variant tests
- `frontend/src/chats/useChats.ts`, `Sidebar.tsx`, `CreateRoomDialog.tsx`, `ChatPage.tsx`, `unread.test.ts`, `ChatPage.test.tsx` - null-safe room handling and the dialog test

## Decisions Made
- Dialog fields ride on the existing chat-list row (K035); the endpoint pins no order
- Plan keeps the chat-list-cost gate for plan 15 (K029 EXPLAIN on demo data); not run here

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Widened messaging_allowed_clause parameter types**
- **Found during:** Task 1
- **Issue:** mypy rejected `ChatMember.user_id` (an InstrumentedAttribute) for the `ColumnElement[int]` parameter
- **Fix:** both parameters typed `ColumnElement[int] | InstrumentedAttribute[int]`
- **Files modified:** backend/app/repositories/friendship.py
- **Committed in:** 3fe2a3e

**2. [Rule 3 - Blocking] Extra frontend compile errors from the nullable room and new required fields**
- **Found during:** Task 2
- **Issue:** `CreateRoomDialog.tsx` and the `chat()` fixture in `unread.test.ts` build typed `ChatListItem` literals without the new required fields
- **Fix:** added `partner_id: null`, `partner: null`, `can_post: true`
- **Files modified:** frontend/src/components/CreateRoomDialog.tsx, frontend/src/chats/unread.test.ts
- **Committed in:** b6f2476

**3. [Plan note] inList change is not what the dialog test proves**
- The plan says the dialog test fails if `inList` still reads `room !== undefined`. A JSON dialog row has `room: null`, and `null !== undefined` is true, so that old expression already kept dialogs open. The test fails against a truthiness form (`!!room`), which is the regression it guards (checked by mutation). The `chat !== undefined` form was applied as planned.

---

**Total deviations:** 2 auto-fixed (2 blocking), 1 plan note
**Impact on plan:** No scope creep.

## Issues Encountered
- Commit message guard refused the attribution trailer the harness asked for (global rule K026); commits carry none.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Next Phase Readiness
- Sidebar, Contacts page and dialog screen can read partner and can_post from the chat list
- Plan 15 still owes the K029 EXPLAIN check of the new lateral on demo-sized data

## Self-Check: PASSED

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
