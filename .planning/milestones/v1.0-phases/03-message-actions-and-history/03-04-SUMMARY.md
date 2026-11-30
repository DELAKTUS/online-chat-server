---
phase: 03-message-actions-and-history
plan: 04
subsystem: backend
tags: [fastapi, websocket, row-lock, policy, message-edit, message-delete]
requires:
  - phase: 03-message-actions-and-history
    provides: get_loaded, Message read schema with edited_at and live reply_to quote, TypingStarted in ServerEvent
provides:
  - PATCH /api/v1/chats/{chat_id}/messages/{seq} answering the full edited message
  - DELETE /api/v1/chats/{chat_id}/messages/{seq} answering 204
  - message.updated (full message) and message.deleted (ids only) events published after commit
  - can_edit_message and can_delete_message policy functions
affects: [03-05 and later frontend plans handling message.updated and message.deleted, Phase 6 admin delete branch, Phase 7 frozen dialogs]
actuals:
  tokens: 6665
  tasks: 3
  commits: 5
plan_head_before: eea5ff56c501154a54688212337f9491e1fdcc20
plan_head_after: 9d7376374eaeef67baea93cba3b435c6b34b26e8
tech-stack:
  added: []
  patterns:
    - read-lock-write-commit-publish on one SELECT ... FOR UPDATE row, losers of a race read None and answer 404
    - existence gate (can_read_chat) before the row lookup so a non-member learns nothing about seqs
key-files:
  created: []
  modified:
    - backend/app/schemas/message.py
    - backend/app/schemas/events.py
    - backend/app/repositories/message.py
    - backend/app/policy.py
    - backend/app/services/message.py
    - backend/app/api/v1/endpoints/messages.py
    - backend/tests/test_api/test_messages.py
    - backend/tests/test_openapi.py
    - backend/tests/test_services/test_message.py
key-decisions:
  - "MessageUpdate requires text (no all-optional Update): text is the only editable field in this phase (K001 deviation from the rule file)"
  - "can_edit_message and can_delete_message stay two functions with the same rule so Phase 6 adds the admin branch to delete alone"
  - "A no-op edit (same text) returns the stored message, writes nothing and publishes nothing"
requirements-completed:
  - MSG-04
  - MSG-05
coverage:
  - id: D1
    description: "The author edits a message over PATCH; the answer is the full message with edited_at set and other members receive message.updated after the commit"
    requirement: MSG-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_author_edit_answers_200_and_reaches_another_members_socket"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_edit_is_published_only_after_the_commit"
        status: pass
    human_judgment: false
  - id: D2
    description: "Edit refusals and validation: 404 chat, 403 non-member and ex-member, 404 missing seq, 403 non-author, 401, 422 seq 0, blank and over-3 KB text; no-op edit writes nothing"
    requirement: MSG-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_edit_*"
        status: pass
    human_judgment: false
  - id: D3
    description: "The author deletes a message over DELETE (204); members receive message.deleted with ids only after the commit; the seq is never reused and the other chat's seq is untouched"
    requirement: MSG-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_author_delete_answers_204_and_reaches_another_members_socket"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_a_deleted_seq_is_never_reused"
        status: pass
    human_judgment: false
  - id: D4
    description: "Edit waiting on a committed delete answers 404 and two concurrent deletes end in one 204 and one 404 under the row lock"
    requirement: MSG-05
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_message.py#test_edit_waiting_on_a_delete_answers_404_once_the_delete_commits"
        status: pass
      - kind: integration
        ref: "backend/tests/test_services/test_message.py#test_two_concurrent_deletes_end_in_one_success_and_one_404"
        status: pass
    human_judgment: false
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 3 Plan 04: Author Edit and Delete Summary

**Author-only message edit and delete over REST on a SELECT ... FOR UPDATE row, committed first and then broadcast as message.updated (full message) or message.deleted (ids only), with edit/delete races ending in a clean 404.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T02:38:00Z
- **Completed:** 2026-11-28T02:41:30Z
- **Tasks:** 3
- **Files modified:** 9

## Accomplishments
- PATCH and DELETE `/api/v1/chats/{chat_id}/messages/{seq}` with the exact refusals of the plan (Chat not found, not a member, This message no longer exists, own messages only)
- `MessageText` base shares one text validator between create and update (K010)
- `get_for_update` lock makes the loser of an edit/delete or delete/delete race read no row and answer 404
- A reply quotes the edited snippet live; a reply to a deleted original reads a null quote
- Full suite 311 passed, ruff and mypy clean

## Task Commits

1. **Task 1: author edit** - RED `d450797` (test), GREEN `0e68e24` (feat)
2. **Task 2: author delete** - RED `99ad2b5` (test), GREEN `d849bb0` (feat)
3. **Task 3: race tests** - `9d73763` (test; no service change was needed)

**Plan metadata:** committed after this summary (docs: complete plan)

## Files Created/Modified
- `backend/app/schemas/message.py` - `MessageText`, `MessageCreate`, `MessageUpdate`
- `backend/app/schemas/events.py` - `MessageUpdated`, `MessageRef`, `MessageDeleted` in `ServerEvent`
- `backend/app/repositories/message.py` - `get_for_update`
- `backend/app/policy.py` - `can_edit_message`, `can_delete_message`
- `backend/app/services/message.py` - `edit_message`, `delete_message`
- `backend/app/api/v1/endpoints/messages.py` - PATCH and DELETE routes
- `backend/tests/test_api/test_messages.py`, `backend/tests/test_openapi.py`, `backend/tests/test_services/test_message.py` - behaviours, event name set, race tests

## Decisions Made
- `MessageUpdate` carries a required `text` instead of the rule file's all-optional Update (planned deviation, K001)
- Two policy functions with the same rule, so Phase 6 extends delete alone
- Same-text edit returns the stored message with no write and no event (D-36)

## Deviations from Plan

None - plan executed exactly as written. Commit messages were first written with literal `\n` sequences and rewritten to proper multi-line bodies before any push (no remote).

## Issues Encountered
None. Mutation check: removing `.with_for_update()` makes both race tests fail, so they pin the lock (K020).

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Threat Flags

None - the two new routes are the ones in the plan's threat register (T-03-09 to T-03-13).

## Next Phase Readiness
- Server side of MSG-04 and MSG-05 is complete; the frontend plans can consume `message.updated` and `message.deleted` frames and the two routes.
- ServerEvent OpenAPI union now lists MessageUpdated and MessageDeleted for the generated TS types.

## Self-Check: PASSED

- `can_edit_message`, `can_delete_message`, `get_for_update`, `message.updated`, `message.deleted` and both refusal texts found by grep
- Commits d450797, 0e68e24, 99ad2b5, d849bb0, 9d73763 are ancestors of HEAD
- Full backend suite 311 passed; ruff check, ruff format --check and mypy app clean

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*
