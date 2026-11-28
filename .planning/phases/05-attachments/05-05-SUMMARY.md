---
phase: 05-attachments
plan: 05
subsystem: api
tags: [fastapi, attachments, lifespan, cleanup, sqlalchemy]

requires:
  - phase: 05-attachments
    provides: attachment rows, get_for_update, policy.can_use_upload (plans 03, 04, 11)
provides:
  - DELETE /api/v1/attachments/{attachment_id} discards an unsent upload
  - AttachmentService.discard and AttachmentService.sweep
  - AttachmentRepository.delete_stale_pending and existing_keys
  - PENDING_UPLOAD_TTL_HOURS setting (24)
  - lifespan startup sweep awaited before the presence task
affects: [05-07, 05-13]

actuals:
  tokens: 4143
  tasks: 2
  commits: 4
plan_head_before: 27ba050f9b7c19fcce77017eff17fd7b1ad9451c
plan_head_after: 5f780e454345353fe013eeb41d0187ced3c16142

tech-stack:
  added: []
  patterns: [row removed and committed before the blob is unlinked, startup sweep awaited in the lifespan before yield]

key-files:
  created: []
  modified:
    - backend/app/core/config.py
    - backend/app/core/lifespan.py
    - backend/app/repositories/attachment.py
    - backend/app/services/attachment.py
    - backend/app/api/v1/endpoints/attachments.py
    - backend/tests/test_api/test_attachments.py
    - backend/tests/test_api/test_id_bounds.py
    - backend/tests/test_services/test_attachment.py
    - backend/tests/test_core/test_lifespan.py

key-decisions:
  - "Discard asks policy.can_use_upload only, no membership check: an uploader who left the room may discard their own unsent upload (user decision 2026-11-28)"
  - "Sweep deletes by sent_at IS NULL, never message_seq, so a deleted message's file keeps its row and blob"
  - "Only canonical UUID file names (str(uuid) == name) are treated as blobs; hex-without-hyphens and other names are left alone"
  - "A missing UPLOAD_DIR is a no-op for the sweep (Path.glob yields nothing)"

requirements-completed: [ATT-01, ATT-07, ATT-08]

coverage:
  - id: D1
    description: "The uploader discards an unsent upload: 204, row and blob gone; other users and unknown ids 404; sent attachments 409; a failed blob removal still answers 204 with a warning"
    requirement: ATT-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_the_uploader_discards_an_unsent_upload_and_its_blob"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_another_users_discard_answers_404_and_keeps_row_and_blob"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_discarding_a_sent_attachment_answers_409_and_keeps_row_and_blob"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_a_blob_that_cannot_be_removed_is_logged_and_the_discard_still_answers_204"
        status: pass
    human_judgment: false
  - id: D2
    description: "Startup sweep removes unsent uploads older than 24 hours and orphan UUID blobs; sent files, deleted-message files, fresh uploads and non-UUID names stay"
    requirement: ATT-08
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_attachment.py#test_the_sweep_removes_stale_unsent_uploads_and_orphan_blobs_and_nothing_else"
        status: pass
      - kind: integration
        ref: "backend/tests/test_services/test_attachment.py#test_an_orphan_that_cannot_be_removed_is_logged_and_the_sweep_goes_on"
        status: pass
    human_judgment: false
  - id: D3
    description: "The lifespan awaits the sweep once before yielding; its tests stub the sweep and need no database"
    requirement: ATT-08
    verification:
      - kind: unit
        ref: "backend/tests/test_core/test_lifespan.py#test_the_attachment_sweep_is_awaited_once_before_the_lifespan_yields"
        status: pass
    human_judgment: false
  - id: D4
    description: "A sent file is never deleted while its chat exists (prohibition): no discard path or sweep predicate touches a row with sent_at set"
    requirement: ATT-07
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_attachment.py#test_the_sweep_removes_stale_unsent_uploads_and_orphan_blobs_and_nothing_else"
        status: pass
    human_judgment: true
    rationale: "Prohibition spans every deletion path in the phase (message delete, leave, account delete); only the discard and sweep paths are test-asserted here"

duration: 4 min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 05: Discard and startup sweep Summary

**DELETE /api/v1/attachments/{id} lets the uploader drop an unsent upload at once, and a lifespan startup sweep removes unsent uploads older than 24 hours plus UUID-named blobs with no row, never a sent file.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T16:47:00Z
- **Completed:** 2026-11-28T16:51:00Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments
- `AttachmentService.discard`: row lock, uploader-only via `policy.can_use_upload` (404 otherwise), 409 once sent, row removed and committed before the blob unlink; an unlink OSError only logs a warning.
- `AttachmentService.sweep`: one DELETE on `sent_at IS NULL AND created_at < now() - 24 h`, commit, then one `existing_keys` query for the canonical-UUID file names and an unlink of each name without a row.
- Lifespan awaits the sweep before the presence task starts; lifespan tests stub it and stay database-free.

## Task Commits

1. **Task 1: discard** - `c454b9c` (test), `18bb2f3` (feat)
2. **Task 2: startup sweep** - `ca2ba30` (test), `5f780e4` (feat)

**Plan metadata:** recorded in the docs commit that follows this summary.

## Files Created/Modified
- `backend/app/services/attachment.py` - discard and sweep
- `backend/app/repositories/attachment.py` - delete_stale_pending, existing_keys
- `backend/app/api/v1/endpoints/attachments.py` - DELETE route
- `backend/app/core/config.py` - PENDING_UPLOAD_TTL_HOURS
- `backend/app/core/lifespan.py` - sweep before the presence task
- tests for discard, id bounds, sweep and lifespan

## Decisions Made
See key-decisions. The canonical-name check on blobs is stricter than the plan's "parses as a UUID" so a hyphenless hex file is never mistaken for an app blob.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Canonical-form check on UUID file names**
- **Found during:** Task 2
- **Issue:** `uuid.UUID()` also parses hyphenless hex and braced forms, so such a file would have been deleted as an orphan although the app never writes that name.
- **Fix:** keep a name only when `str(uuid.UUID(name)) == name`; test with a hex-named file.
- **Files modified:** backend/app/services/attachment.py, backend/tests/test_services/test_attachment.py
- **Committed in:** 5f780e4

**2. [Plan wording] Missing UPLOAD_DIR tolerated**
- The sweep lists with `Path.glob`, so a not-yet-created upload directory (before the first upload) is a no-op instead of failing startup. Covered by a test.

---

**Total deviations:** 1 auto-fixed (Rule 2), 1 clarification. **Impact:** none on scope.

## Issues Encountered
- K020 mutation proofs: dropping the policy refusal, swallowing a different exception type on unlink, sweeping on message_seq, and dropping the canonical-name check each fail a test. Two plan-listed mutations do not fail any test and cannot in a one-transaction fixture: unlinking before the commit in discard (end state identical) and skipping the commit before the orphan pass (the same session sees its own delete).
- EXPLAIN (K029) was not run: the stale DELETE is served by the partial index ix_attachments_pending_created_at and existing_keys by uq_attachments_storage_key, but this was not measured on demo data.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
Discard endpoint ready for the pending-chip x in the composer (frontend plan). No blockers.

## Self-Check: PASSED

Files and commits c454b9c, 18bb2f3, ca2ba30, 5f780e4 verified; full backend suite 564 passed, ruff and mypy clean.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
