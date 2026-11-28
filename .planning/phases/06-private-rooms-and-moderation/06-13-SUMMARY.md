---
phase: 06-private-rooms-and-moderation
plan: 13
subsystem: api
tags: [fastapi, attachments, rooms, cascade-delete, file-storage]

requires:
  - phase: 05-attachments
    provides: attachments table cascading with chats, UPLOAD_DIR blobs keyed by storage_key, download route with per-request policy check
  - phase: 06-private-rooms-and-moderation
    provides: RoomService.delete_write_step from plan 07
provides:
  - AttachmentRepository.storage_keys_by_chat listing every blob key of a chat
  - RoomService.delete_write_step unlinking the room's blobs after commit, one warning per failed blob
  - backend/tests/test_api/test_room_files.py covering file fate on room delete, ban, removal and admin message delete
affects: [phase-08]

actuals:
  tokens: 2000
  tasks: 2
  commits: 3
plan_head_before: d46956c351a66e784352cd3700456e7b7095420a
plan_head_after: 40a303e383898cca7e35e70a3c48f6eef039118b

tech-stack:
  added: []
  patterns:
    - "A destructive write step reads blob keys in a separate statement before the chats DELETE and unlinks them in its after-commit closure"

key-files:
  created:
    - backend/tests/test_api/test_room_files.py
  modified:
    - backend/app/repositories/attachment.py
    - backend/app/services/room.py

key-decisions:
  - "Blob unlink runs in the after-commit closure after revocations and invitation events, so a failed unlink never fails the request and the startup sweep removes leftovers"
  - "No index added for the cascade's SET NULL lookup: uq_attachments_message already indexes (chat_id, message_seq)"

requirements-completed: [ROOM-08, MOD-09]

coverage:
  - id: D1
    description: "Deleting a room removes its attachment rows and unlinks every blob (sent or pending), leaving other rooms untouched"
    requirement: ROOM-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_files.py#test_deleting_a_room_removes_its_attachment_rows_and_blobs_and_spares_other_rooms"
        status: pass
    human_judgment: false
  - id: D2
    description: "A blob that fails to unlink is logged and the other blobs are still removed; the request answers 204"
    requirement: ROOM-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_files.py#test_a_blob_that_fails_to_unlink_is_logged_and_the_others_are_still_removed"
        status: pass
    human_judgment: false
  - id: D3
    description: "A banned or removed user gets 403 on the room's files at once; the download is sent with Cache-Control private, no-cache"
    requirement: MOD-09
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_files.py#test_a_user_who_loses_the_room_gets_403_on_its_files_at_once_and_nothing_is_cached"
        status: pass
    human_judgment: false
  - id: D4
    description: "After a room is deleted its file answers 404; an admin deleting a member's message keeps the attachment row and blob and the file answers 404"
    requirement: MOD-09
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_files.py#test_the_file_of_a_deleted_room_answers_404"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_files.py#test_an_admin_deleting_a_members_message_keeps_the_file_row_and_blob_and_hides_the_file"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 13: Room files on delete and lost access Summary

**Room delete now unlinks every blob of the room after commit through the shared delete step, with tests proving bans cut file downloads at once, responses are private/no-cache, and an admin's message delete keeps the file.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T19:53:53Z
- **Completed:** 2026-11-28T19:57:00Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- `storage_keys_by_chat` reads every blob key of a chat (sent or pending) and `delete_write_step` unlinks them with `asyncio.to_thread` after the commit, logging a warning per failed blob; Phase 8 account deletion inherits this through the same step
- Attachment rows go with the chats row through Phase 5's cascade; other rooms' rows and blobs are untouched
- Tests prove 403 right after ban and removal, 404 after room delete, `Cache-Control` containing `private` and `no-cache`, and that an admin message delete leaves the row and blob while the download answers 404

## Task Commits

1. **Task 1: Room delete unlinks the room's blobs after the commit** - `c71f267` (test, RED), `e30a9f4` (feat, GREEN)
2. **Task 2: Files follow lost access at once; admin message delete keeps the file** - `40a303e` (test)

**Plan metadata:** docs commit (SUMMARY, STATE, ROADMAP, REQUIREMENTS)

## TDD Gate Compliance

RED: `test_deleting_a_room_removes_its_attachment_rows_and_blobs_and_spares_other_rooms` failed on the planned assertion (blobs of the deleted room still on disk after 204, attachment rows already gone through the cascade). GREEN: `e30a9f4` made both Task 1 tests pass. Task 2 adds regression tests over existing Phase 5 behavior, so it has no RED step by design.

## Files Created/Modified
- `backend/app/repositories/attachment.py` - `storage_keys_by_chat`
- `backend/app/services/room.py` - blob key read before the chats DELETE and unlink in the after-commit closure
- `backend/tests/test_api/test_room_files.py` - room delete, failing unlink, ban/removal download refusal, cache header, admin message delete

## Decisions Made
- Unlink after revocations and invitation events inside the after-commit closure, per the plan; a hub failure there would leave blobs for the startup sweep (D-11)
- No index added: `uq_attachments_message` already indexes the (chat_id, message_seq) lookup used by the cascade's SET NULL

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Phase 6 plans are complete; backend suite 681 passed, ruff, ruff format and mypy clean
- Phase 8 account deletion can call `delete_write_step` per owned room and get file removal

## Self-Check: PASSED

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
