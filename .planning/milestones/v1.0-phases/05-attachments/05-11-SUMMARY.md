---
phase: 05-attachments
plan: 11
subsystem: api
tags: [fastapi, sqlalchemy, attachments, row-locking, postgres]

requires:
  - phase: 05-attachments
    provides: attachments table, Attachment read schema, attachment_repository, upload and upload_dir fixtures (plan 02)
provides:
  - Message.attachment viewonly relationship loaded by LOADERS, so the 201, message.created, message.updated and every history page carry attachment or null
  - MessageCreate.attachment_id and MessageCreate.comment
  - AttachmentRepository.get_for_update and policy.can_use_upload
  - bind step in MessageService.send (chat lock, then attachment row lock, one commit)
  - test_repositories/test_attachment.py constraint and FK-action tests
affects: [05-04, 05-05, 05-12]

actuals:
  tokens: 4896
  tasks: 2
  commits: 2
plan_head_before: 3fd33f46a367a5f246b63ce7ed038ddd194ca7d3
plan_head_after: c41cbf4cfe9567743a1c9bb4637ee1b3143ce57d

tech-stack:
  added: []
  patterns: [viewonly composite relationship for a row bound by (chat_id, seq), FOR UPDATE after the chat row lock with a sent_at check, uploader right as a synchronous policy function]

key-files:
  created:
    - backend/tests/test_repositories/test_attachment.py
  modified:
    - backend/app/models/message.py
    - backend/app/schemas/message.py
    - backend/app/repositories/attachment.py
    - backend/app/repositories/message.py
    - backend/app/services/message.py
    - backend/app/policy.py
    - backend/tests/test_api/test_attachments.py
    - backend/tests/test_api/test_id_bounds.py
    - backend/tests/test_realtime/test_ws.py

key-decisions:
  - "get_for_update(attachment_id) serves the send now and plan 05's discard; the base update writes message_seq, sent_at and comment"
  - "can_use_upload is synchronous and answers the uploader right for bind (D-09) and discard (D-11); a refusal answers 404"
  - "sent_at, not message_seq, marks an attachment as sent, so a deleted message's file cannot be sent again (D-25)"

requirements-completed: [ATT-01, ATT-04, ATT-07]

coverage:
  - id: D1
    description: "Sending attachment_id binds the upload in the send transaction and the 201, message.created and history carry the attachment (null on other messages)"
    requirement: ATT-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_a_sent_upload_is_bound_and_rides_the_201_the_event_and_history"
        status: pass
    human_judgment: false
  - id: D2
    description: "Unknown, another member's and another chat's upload answer 404; a sent upload or one of a deleted message answers 409; no seq gap; retry binds once"
    requirement: ATT-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py (six binding-refusal tests)"
        status: pass
    human_judgment: false
  - id: D3
    description: "The table refuses a second attachment per message, cross-chat message_seq, oversize file, oversize image, oversize comment and a bound row without sent_at; message delete, uploader delete and chat delete act per D-03, D-23, D-25"
    requirement: ATT-07
    verification:
      - kind: integration
        ref: "backend/tests/test_repositories/test_attachment.py"
        status: pass
    human_judgment: false
  - id: D4
    description: "Two concurrent sends of one attachment give one 201 and one 409 (row lock plus sent_at check)"
    requirement: ATT-01
    verification: []
    human_judgment: true
    rationale: "The savepoint test fixture cannot run two transactions; Phase 8 PERF-05 runs the race"

duration: 6min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 11: Attachment binding Summary

**POST /chats/{id}/messages with attachment_id binds the member's own upload inside the send transaction (chat lock, then attachment FOR UPDATE, sent_at check) and every message payload carries attachment or null through a viewonly composite relationship**

## Performance

- **Duration:** about 6 min
- **Started:** 2026-11-28T16:26:59Z
- **Completed:** 2026-11-28T16:32:30Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments

- Bind in the send transaction: message_seq, sent_at and comment written before the single commit; refusals roll back so chats.last_seq and messages are unchanged.
- Message.attachment is viewonly with lazy="raise" and joined into LOADERS: one query per history page, and db.delete(message) cannot null attachments.chat_id.
- Binding rules and table invariants covered by 16 new tests; whole backend suite 443 passed, ruff and mypy clean.
- Falsifiability proven (K020): can_use_upload returning True, dropping the chat comparison, checking message_seq instead of sent_at, and turning fk_attachments_message into CASCADE each fail a test.

## Task Commits

1. **Task 1: Bind the upload at send and carry the attachment on every message payload** - `069f57d` (feat)
2. **Task 2: Binding rules and the database invariants, each proven by a test** - `c41cbf4` (test)

**Plan metadata:** recorded in the docs(05-11) commit that holds this file.

_Task 2 is tdd: the service from Task 1 already enforced the rules, so tests passed on first run; the mutation checks above are the RED evidence. One mutation (sent_at to message_seq) first passed, which exposed the missing deleted-message test; it was added and then failed under the mutation._

## Files Created/Modified

- `backend/app/models/message.py` - Message.attachment viewonly relationship
- `backend/app/schemas/message.py` - attachment on Message, attachment_id and comment on MessageCreate
- `backend/app/repositories/attachment.py` - get_for_update
- `backend/app/repositories/message.py` - joinedload(Message.attachment) in LOADERS
- `backend/app/services/message.py` - bind step in send
- `backend/app/policy.py` - can_use_upload
- `backend/tests/test_api/test_attachments.py` - bind, refusal and deleted-message tests
- `backend/tests/test_repositories/test_attachment.py` - constraint and FK-action tests
- `backend/tests/test_api/test_id_bounds.py` - attachment_id above int column answers 422
- `backend/tests/test_realtime/test_ws.py` - message fixture and exact-key assertion gain attachment

## Decisions Made

See key-decisions. A retry after a lost 201 may answer "Attachment already sent" instead of "Message already sent"; both are 409.

## Deviations from Plan

**1. [Rule 3 - Blocking] test_ws.py exact-shape fixtures needed the new field**
- **Found during:** Task 1 verify
- **Issue:** `message_event` builds `Message(...)` without `attachment` (now required) and the frame key set lacked it. The plan listed test_ws.py as staying green but only named the body comparison.
- **Fix:** pass `attachment=None` and add `"attachment"` to the expected key set.
- **Files modified:** backend/tests/test_realtime/test_ws.py
- **Committed in:** 069f57d

**2. [Plan gap] Deleted-message re-send test added**
- **Found during:** Task 2 mutation check
- **Issue:** no listed behavior failed when sent_at was swapped for message_seq, so D-25's re-send refusal was unproven.
- **Fix:** test_an_attachment_of_a_deleted_message_cannot_be_sent_again.
- **Committed in:** c41cbf4

**Total deviations:** 2 auto-fixed (1 blocking, 1 coverage gap). **Impact:** none on behavior.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None. The comment is stored as sent; plan 04 adds its rules and the blank-text exception.

## Next Phase Readiness

Plan 12 can serve a bound file (policy-checked download); plan 04 can add comment rules; plan 05 can reuse get_for_update and can_use_upload for discard. Shared requirement IDs stay open until their sibling plans finish.

## Threat Flags

None.

## Self-Check: PASSED

- Created and modified files exist; commits 069f57d and c41cbf4 are ancestors of HEAD; `git rev-list --count 3fd33f4..HEAD` is 2.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
