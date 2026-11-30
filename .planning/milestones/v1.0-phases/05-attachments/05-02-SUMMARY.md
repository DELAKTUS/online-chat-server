---
phase: 05-attachments
plan: 02
subsystem: api
tags: [fastapi, uploads, postgres, alembic, python-multipart]

requires:
  - phase: 05-attachments
    provides: python-multipart 0.0.34 pinned and approved (plan 01)
provides:
  - attachments table (migration 0009) with composite message FK, uq_attachments_message, size, image-size, comment-size and bound-is-sent CHECKs, and the pending-sweep partial index
  - POST /api/v1/attachments (multipart chat_id + file) answering 201 with the unsent attachment
  - UPLOAD_DIR, MAX_FILE_BYTES, MAX_IMAGE_BYTES settings
  - upload_dir (autouse) and upload test fixtures
affects: [05-03, 05-04, 05-05, 05-07, 05-11, 05-12]

actuals:
  tokens: 3573
  tasks: 2
  commits: 2
plan_head_before: 9e350fdf53e6d51a63d10972b68731b93391981b
plan_head_after: 16e09f3140fb08e572ad4ec344c0b6f6e74b8041

tech-stack:
  added: []
  patterns: [blob under UPLOAD_DIR/uuid4 with the client name kept only in the database, composite FK with ON DELETE SET NULL (message_seq)]

key-files:
  created:
    - backend/app/models/attachment.py
    - backend/migrations/versions/0009_create_attachments.py
    - backend/app/schemas/attachment.py
    - backend/app/repositories/attachment.py
    - backend/app/services/attachment.py
    - backend/app/api/v1/endpoints/attachments.py
    - backend/tests/test_api/test_attachments.py
  modified:
    - backend/app/core/config.py
    - backend/app/models/models.py
    - backend/app/api/v1/api.py
    - backend/tests/conftest.py

key-decisions:
  - "Migration numbered 0009 (down_revision 0008) because Phase 6 migrations 0007 and 0008 were already at the base"
  - "Upload cleanup unlinks the blob on any BaseException between the copy and the commit, so a cancelled request leaves no orphan"

requirements-completed: [ATT-01, ATT-04, ATT-08]

coverage:
  - id: D1
    description: "A member's multipart upload answers 201, stores the bytes under UPLOAD_DIR/<storage_key> and an unsent row (message_seq and sent_at NULL)"
    requirement: ATT-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_a_member_uploads_a_file_stored_under_a_random_key_as_an_unsent_row"
        status: pass
    human_judgment: false
  - id: D2
    description: "attachments table and migration 0009 match the model (autogenerate diff empty, CHECK names equal)"
    requirement: ATT-08
    verification:
      - kind: integration
        ref: "backend/tests/test_migrations.py#test_migrations_match_models"
        status: pass
    human_judgment: false
  - id: D3
    description: "A non-member or unknown-chat upload is refused with 403 or 404 and leaves no file in UPLOAD_DIR"
    requirement: ATT-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_a_non_member_upload_is_refused_and_leaves_no_file"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_an_upload_to_an_unknown_chat_is_refused_and_leaves_no_file"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 02: Upload slice Summary

**POST /api/v1/attachments stores a member's file under a random UUID key in UPLOAD_DIR plus an unsent row in the new attachments table (migration 0009), refusing non-members and unknown chats before touching the disk**

## Performance

- **Duration:** about 3 min
- **Started:** 2026-11-28T16:22:30Z
- **Completed:** 2026-11-28T16:25:30Z
- **Tasks:** 2 (1 tracer, 1 auto/tdd)
- **Files modified:** 11

## Accomplishments

- Attachments data model: composite FK `fk_attachments_message` to `messages (chat_id, seq)` with `ON DELETE SET NULL (message_seq)`, one attachment per message, unique storage key, binary 20 MB / 3 MB CHECKs, 3 KB comment CHECK, bound-implies-sent CHECK, partial index for the pending sweep.
- Upload route and service through every layer; the blob path is `UPLOAD_DIR / str(uuid4())` only, the client name never touches the path (T-05-03).
- Tracer verified end to end: 201 body, one blob named the storage key holding the bytes, row unsent. Whole backend suite: 426 passed; ruff and mypy clean.

## Task Commits

1. **Task 1: Tracer part 1, upload into the attachments table and the upload directory** - `1d57178` (feat)
2. **Task 2: Upload refuses non-members and unknown chats** - `16e09f3` (test)

**Plan metadata:** recorded in the docs(05-02) commit that holds this file.

_Task 2 is tdd: the service already enforced the rules from Task 1, so the tests passed on first run. Falsifiability proven (K020): removing the can_post check fails the non-member test (201 instead of 403); removing the chat lookup fails the unknown-chat test (403 instead of 404)._

## Files Created/Modified

- `backend/app/models/attachment.py` - Attachment model, constraints and indexes
- `backend/migrations/versions/0009_create_attachments.py` - table, constraints, two indexes
- `backend/app/schemas/attachment.py` - read schema
- `backend/app/repositories/attachment.py` - repository and singleton
- `backend/app/services/attachment.py` - upload with blob cleanup on failure
- `backend/app/api/v1/endpoints/attachments.py` - POST route
- `backend/app/core/config.py` - UPLOAD_DIR, MAX_FILE_BYTES, MAX_IMAGE_BYTES
- `backend/tests/conftest.py` - upload_dir and upload fixtures
- `backend/tests/test_api/test_attachments.py` - tracer and access tests

## Decisions Made

- Blob writer creates `UPLOAD_DIR` if absent (`mkdir parents, exist_ok`) so a fresh volume works without a prior step.

## Deviations from Plan

**1. [Plan rule - renumber] Migration is 0009, not 0007**
- **Found during:** Task 1 step 4 (`alembic heads` printed 0008)
- **Issue:** the base commit already holds Phase 6 migrations 0007_create_room_invitations and 0008_pin_room_owner_admin.
- **Fix:** file `0009_create_attachments.py`, `revision = "0009"`, `down_revision = "0008"`, per the plan's own chain-onto-head rule. Phase 6 work in the main checkout may also add a 0009; whichever merges second must renumber.
- **Files modified:** backend/migrations/versions/0009_create_attachments.py
- **Verification:** test_migrations passes (autogenerate diff empty)
- **Committed in:** 1d57178

**2. [Rule 3 - Blocking] ruff line-length and import formatting**
- **Found during:** Task 1 verify
- **Issue:** the migration had a 102-char line and `api.py` import exceeded 100 columns.
- **Fix:** `ruff format` on both files.
- **Committed in:** 1d57178

**Total deviations:** 2 (1 renumber per plan rule, 1 formatting). **Impact:** none on behavior.

Acceptance criterion `grep -c 'fk_attachments_message'` on the renumbered file prints 1 as expected.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required. The compose volume for `/data/uploads` is a later plan's step.

## Known Stubs

Intentional until later plans: stored mime is fixed to `application/octet-stream` and the name is the raw `upload.filename` (plan 03 adds classification, size limits and name cleaning). Not recorded in the windows ledger because plan 03 resolves them.

## Next Phase Readiness

Plan 03 can replace the copy with the bounded classifying copy; plan 11 can bind `message_seq`/`sent_at` at send; plan 12 can add the policy-checked download. Shared requirement IDs stay open until their sibling plans finish.

## Self-Check: PASSED

- All 7 created and 4 modified files exist; commits `1d57178` and `16e09f3` are ancestors of HEAD; `git rev-list --count 9e350fd..HEAD` is 2.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
