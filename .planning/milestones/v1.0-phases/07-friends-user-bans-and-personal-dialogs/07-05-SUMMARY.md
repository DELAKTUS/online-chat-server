---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 05
subsystem: api
tags: [fastapi, policy, dialogs, websocket, pytest]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: partner lateral and dialog rows (07-04), messaging_allowed (07-02), befriend helper and dialogs on accept (07-03)
provides:
  - policy.post_refusal returning None, "You are not a member of this chat" or "This conversation is read-only"
  - can_post delegating to post_refusal, so the WebSocket typing branch is dialog-aware with no change
  - ChatMemberRepository.partner_id reusing the plan-04 partner lateral
  - message send, edit, delete and attachment upload answering 403 with the policy text
affects: [07-06 user bans, 07-08 unfriend, 07-13 frontend read-only composer, 07-15 phase gate]

actuals:
  tokens: 5360
  tasks: 2
  commits: 2
plan_head_before: 16eb0eb9e14beebc92711eb25e9cccf29613ef1f
plan_head_after: 00411d28bb8bd09e2759e6bbdf98f77ad8b26880

tech-stack:
  added: []
  patterns:
    - "One policy function returns the refusal text; services raise 403 with it, so no service holds the text"
    - "Read-only dialog is derived on every call from friendship, ban and partner rows, never stored"

key-files:
  created: []
  modified:
    - backend/app/policy.py
    - backend/app/repositories/chat_member.py
    - backend/app/services/message.py
    - backend/app/services/attachment.py
    - backend/tests/test_policy.py
    - backend/tests/test_api/test_dialogs.py
    - backend/tests/test_api/test_messages.py
    - backend/tests/test_realtime/test_typing.py

key-decisions:
  - "Edit and delete in a read-only dialog answer the read-only text before the authorship check"
  - "A dialog whose partner row is gone is read-only through the same branch, no extra code"
  - "A send racing a ban is not locked; its outcome equals a message sent just before the ban"

requirements-completed: [FRND-07, FRND-09, MSG-02]

coverage:
  - id: D1
    description: "A dialog is writable only while the pair are friends and neither banned the other; otherwise send, edit, delete and upload answer 403 This conversation is read-only for both participants and for every cause"
    requirement: FRND-09
    verification:
      - kind: unit
        ref: "backend/tests/test_policy.py#test_post_refusal_makes_a_dialog_read_only_for_both_after_a_ban"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_dialogs.py#test_a_read_only_dialog_refuses_send_edit_delete_and_upload_to_the_remaining_members"
        status: pass
    human_judgment: false
  - id: D2
    description: "A read-only dialog keeps history and attachment downloads readable to both participants and closed to a third user; friends upload and both download"
    requirement: FRND-07
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_dialogs.py#test_a_read_only_dialog_keeps_history_and_files_readable_to_both_and_closed_to_a_stranger"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_dialogs.py#test_friends_upload_into_the_dialog_and_both_download_the_file"
        status: pass
    human_judgment: false
  - id: D3
    description: "A typing frame from a user who cannot post in the dialog is dropped, the socket stays open"
    requirement: FRND-07
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_typing.py#test_typing_in_a_read_only_dialog_is_dropped_and_the_socket_stays_open"
        status: pass
    human_judgment: false
  - id: D4
    description: "Every room-only route answers 404 on a dialog chat id and writes no member, ban or invitation row"
    requirement: MSG-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_dialogs.py#test_a_room_only_route_answers_404_on_a_dialog_and_changes_nothing"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 05: Read-only dialogs Summary

**policy.post_refusal makes a dialog read-only for both participants whenever the pair are not friends or either banned the other, with one 403 text for send, edit, delete and upload, while history and downloads stay open and room-only routes 404 on a dialog id**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-29T00:10:50Z
- **Completed:** 2026-11-29T00:15:40Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- `post_refusal` is the single decision for writes; `can_post` is `post_refusal(...) is None`, so the typing branch of the WebSocket handler needed no edit.
- `ChatMemberRepository.partner_id` reuses the module-level partner lateral from plan 04 (no second partner query).
- Message `send`, `edit_message`, `delete_message` and attachment `upload` raise 403 with the policy text; `history` and `open_download` still ask `can_read_chat`.
- Tests cover all four causes (unfriend, ban either direction, partner row gone), kept reads, a stranger, writable upload, typing and the room-only routes.

## Task Commits

1. **Task 1: One post refusal decides sends, edits, deletes and uploads in dialogs** - `0e8ee8b` (feat)
2. **Task 2: Typing is dropped in read-only dialogs and room-only routes cannot touch a dialog** - `00411d2` (test)

**Plan metadata:** committed separately (docs: complete plan)

## Files Created/Modified
- `backend/app/policy.py` - post_refusal, can_post delegating to it
- `backend/app/repositories/chat_member.py` - partner_id
- `backend/app/services/message.py` - post_refusal in send, edit_message, delete_message
- `backend/app/services/attachment.py` - post_refusal in upload
- `backend/tests/test_policy.py` - post_refusal cases, befriended dialog in the delete-policy test
- `backend/tests/test_api/test_dialogs.py` - read-only, kept-read, room-only route cases
- `backend/tests/test_api/test_messages.py` - dialog delete test befriends the pair
- `backend/tests/test_realtime/test_typing.py` - dialog typing cases

## Decisions Made
- Edit and delete of any message in a read-only dialog answer the read-only text before the authorship check (D-25).
- A dialog whose partner row is gone is read-only through the same branch (D-15, D-24).
- A message send racing a ban is not locked (RESEARCH Pattern 2, K006).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Two existing tests relied on an unfriended dialog being writable**
- **Found during:** Task 1 (full suite run)
- **Issue:** `test_can_delete_message_refuses_the_other_member_of_a_dialog` and `test_in_a_dialog_a_member_cannot_delete_the_other_members_message` built a dm with no friendship and expected the owner to post or delete; that is read-only now (FRND-09)
- **Fix:** both create the friendship row before asserting; their asserted behaviour is unchanged
- **Files modified:** backend/tests/test_policy.py, backend/tests/test_api/test_messages.py
- **Committed in:** 0e8ee8b

**2. [Rule 3 - Blocking] Member-removal route needs a required cause query**
- **Found during:** Task 2
- **Issue:** `DELETE /rooms/{c}/members/{bob}` without `cause` answers 422, not 404
- **Fix:** the route test uses `?cause=removed` and `?cause=banned` (eleven cases instead of ten)
- **Files modified:** backend/tests/test_api/test_dialogs.py
- **Committed in:** 00411d2

---

**Total deviations:** 2 auto-fixed (1 bug in tests, 1 blocking)
**Impact on plan:** None on scope. Task 2 needed no production change: every room-only route already 404s on a dialog id.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Server side of FRND-07 and FRND-09 is done; the frontend can read `can_post` from the chat list (plan 04) and show the same text on a 403.
- Unfriend and ban endpoints (later plans) get read-only dialogs with no further policy work.

## Self-Check: PASSED
- Commits `0e8ee8b` and `00411d2` are ancestors of HEAD.
- Full backend suite: 776 passed; ruff and mypy clean.
- Acceptance greps: post_refusal x1 def, x3 in message.py, x1 in attachment.py, read-only text x1 in policy.py and x0 in message.py.

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
