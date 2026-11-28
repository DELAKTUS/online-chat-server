---
phase: 05-attachments
plan: 04
subsystem: api
tags: [fastapi, pydantic, attachments, comment, message-edit]

requires:
  - phase: 05-attachments
    provides: attachment rows, Message.attachment, upload route, access policy (plans 02, 11, 12)
provides:
  - comment normaliser shared by MessageCreate and MessageUpdate, exact D-07 texts
  - blank text accepted on send and edit only when an attachment carries the message
  - quote snippet falls back to the attachment file name
  - AttachmentRepository.get_by_message
  - edit carries the comment, comment-only edits count as an edit
affects: [05-05, 05-07, 05-13]

actuals:
  tokens: 4172
  tasks: 2
  commits: 4
plan_head_before: 10b842bbd6f71b6013e266135cdc18b2cfa49a53
plan_head_after: 519ab31007745e73f803c2bd91472d86bb621379

tech-stack:
  added: []
  patterns: [Annotated AfterValidator type shared by two request schemas, PATCH semantics through model_fields_set]

key-files:
  created: []
  modified:
    - backend/app/schemas/message.py
    - backend/app/services/message.py
    - backend/app/repositories/message.py
    - backend/app/repositories/attachment.py
    - backend/tests/test_schemas/test_message.py
    - backend/tests/test_api/test_messages.py

key-decisions:
  - "Absent comment key keeps the stored comment, null clears it (model_fields_set); a comment for a message without an attachment is ignored"
  - "Edit blank-text 422 moved to the service and its detail is a string"
  - "Concurrent edits rely on the message row lock from get_for_update; no test, as the savepoint fixture cannot run two transactions"

requirements-completed: [ATT-01, ATT-04, ATT-07, ATT-09]

coverage:
  - id: D1
    description: "Blank text with an attachment is accepted on send and edit; blank text without one answers 422 'Message cannot be empty'"
    requirement: ATT-01
    verification:
      - kind: unit
        ref: "backend/tests/test_schemas/test_message.py#test_blank_text_is_accepted_with_an_attachment"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_attachment_only_send_stores_empty_text_and_binds_the_attachment"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_edit_of_an_attachment_message_may_clear_its_text"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_edit_to_blank_text_answers_422"
        status: pass
    human_judgment: false
  - id: D2
    description: "Comment is trimmed, blank stored as NULL, NUL and over 3,072 UTF-8 bytes after trimming answer 422 with the D-07 texts on send and edit"
    requirement: ATT-04
    verification:
      - kind: unit
        ref: "backend/tests/test_schemas/test_message.py (comment tests)"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_oversize_comment_answers_422_and_leaves_the_upload_unsent"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_an_edit_with_an_oversize_comment_answers_422"
        status: pass
    human_judgment: false
  - id: D3
    description: "A reply to an attachment-only message quotes the file name, cut at 100 characters, in history and message.created; the quote wire shape is unchanged"
    requirement: ATT-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_a_reply_to_an_attachment_only_message_quotes_the_file_name"
        status: pass
      - kind: unit
        ref: "backend/tests/test_schemas/test_message.py#test_quote_falls_back_to_the_file_name_when_the_text_is_empty"
        status: pass
    human_judgment: false
  - id: D4
    description: "Edit changes comment with text in one edit; comment-only change sets edited_at and publishes message.updated with the new comment; an edit changing nothing writes and publishes nothing; absent comment key keeps it"
    requirement: ATT-07
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py (comment edit tests)"
        status: pass
    human_judgment: false
  - id: D5
    description: "Two concurrent edits of one message serialize on the message row lock"
    requirement: ATT-04
    verification: []
    human_judgment: true
    rationale: "Backstop truth: the savepoint fixture cannot run two transactions, so only the existing get_for_update lock guarantees it"

duration: 4 min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 04: Comment rules, blank text with an attachment, and comment edit Summary

**Message send and edit accept blank text when an attachment carries the message, normalise the comment with the D-07 texts, edit the comment together with the text, and quote the file name of an attachment-only original.**

## Performance

- **Duration:** 4 min
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- Shared `Comment` type (strip, NUL and 3,072-byte checks, blank to None) on MessageCreate and MessageUpdate; blank-text rule on MessageCreate moved to a model validator keyed on attachment_id
- `edit_message` looks up the attachment under the message row lock, refuses blank text only for text-only messages, and counts a comment change as an edit (one commit, one message.updated)
- `_WithSnippet` falls back to the attachment file name; reply_to loader joins the quoted message's attachment

## Task Commits

1. **Task 1: comment rules, blank text, file-name quote** - `68f941a` (test), `c70cf2c` (feat)
2. **Task 2: comment edit and blank-text rule for edits** - `e852b1c` (test), `519ab31` (feat)

**Plan metadata:** committed with this summary (docs)

## Files Created/Modified
- `backend/app/schemas/message.py` - Comment type, MessageCreate blank-text validator, MessageUpdate.comment, quote fallback
- `backend/app/services/message.py` - edit with comment and attachment-aware blank rule
- `backend/app/repositories/attachment.py` - get_by_message
- `backend/app/repositories/message.py` - reply_to attachment loader
- `backend/tests/test_schemas/test_message.py`, `backend/tests/test_api/test_messages.py` - behaviors above

## Decisions Made
- PATCH semantics via model_fields_set: absent key keeps the comment, null clears it
- A comment sent for a message without an attachment is ignored
- The edit blank-text 422 now comes from the service with a string detail

## Deviations from Plan

None - plan executed exactly as written. (Commit messages carry no attribution trailer, per the user's K026 rule, which overrides the attribution reminder.)

## Issues Encountered
- mypy rejected `attachment_repository.update(db_obj=attachment)` for `Attachment | None`; the update guard became `if attachment and comment_changed`.
- Two edit tests that spy on the hub saw the send's message.created; they clear the captured events after the send.

## Known Stubs

None.

## Threat Flags

None - T-05-10 mitigated by the shared normaliser (NUL, 3,072 bytes) backed by ck_attachments_comment_size.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
Server side of comment and attachment-only messages is done; the SPA (plan 07) can send text "" with attachment_id and a comment, and edit it with PATCH.

Full backend suite: 552 passed; ruff and mypy clean.

## Self-Check: PASSED

- All six modified files exist; commits 68f941a, c70cf2c, e852b1c, 519ab31 are ancestors of HEAD.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
