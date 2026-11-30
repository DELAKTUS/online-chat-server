---
phase: 05-attachments
plan: 12
subsystem: api
tags: [fastapi, attachments, download, policy, content-disposition, nosniff]

requires:
  - phase: 05-attachments
    provides: upload route, attachment_service, attachments table with ON DELETE SET NULL (message_seq), send-time binding (plans 02 and 11)
provides:
  - INLINE_IMAGE_TYPES and AttachmentService.open_download
  - GET /api/v1/attachments/{attachment_id}/file
  - download access matrix, id-bound and delete-keeps-file / lost-access tests
affects: [05-03, 05-04, 05-13]

actuals:
  tokens: 3109
  tasks: 3
  commits: 3
plan_head_before: be47ff63516a78f9b68bc30ad75e82e2b46aa752
plan_head_after: fa691a8d0c2acd969735f48261a27a1c7288e328

tech-stack:
  added: []
  patterns: [stat-before-FileResponse so a missing blob is a 404, Content-Disposition built by hand with filename*=UTF-8'' and quote(name, safe="")]

key-files:
  created:
    - backend/tests/test_api/test_attachment_access.py
  modified:
    - backend/app/services/attachment.py
    - backend/app/api/v1/endpoints/attachments.py
    - backend/tests/test_api/test_attachments.py
    - backend/tests/test_api/test_id_bounds.py

key-decisions:
  - "Cache-Control: private, no-cache on every download, because access can be revoked at any moment"
  - "open_download answers 404 for a row with message_seq NULL, so unsent uploads and files of deleted messages are never served, even to the uploader"

requirements-completed: [ATT-06, ATT-07, ATT-09]

coverage:
  - id: D1
    description: "A current member downloads a sent file; the response carries Content-Disposition (inline only for the four raster types), nosniff and private no-cache"
    requirement: ATT-09
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_a_member_downloads_a_sent_file_with_the_disposition_nosniff_and_no_cache_headers"
        status: pass
    human_judgment: false
  - id: D2
    description: "Unknown id, unsent upload and missing blob answer 404; a non-member answers 403; a member who joined after the send downloads"
    requirement: ATT-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py (five download-matrix tests)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Both attachment routes answer 422 for an id above the integer column"
    requirement: ATT-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_id_bounds.py (upload chat_id and download attachment_id)"
        status: pass
    human_judgment: false
  - id: D4
    description: "A message delete keeps the row (message_seq NULL, sent_at set) and the blob and the file answers 404; an uploader who left gets 403 on download, edit and delete, others keep 200, rejoin restores download"
    requirement: ATT-07
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_attachment_access.py (four tests)"
        status: pass
    human_judgment: false
  - id: D5
    description: "Inline image rendering and stored-XSS safety of served files in a real browser"
    requirement: ATT-09
    verification: []
    human_judgment: true
    rationale: "Stored type is still application/octet-stream until plan 03 sniffs it; browser behaviour is checked in the phase UAT"

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 12: Policy-checked attachment download Summary

**GET /api/v1/attachments/{id}/file streams a sent file to current members only, with a hand-built Content-Disposition (inline for four raster types, attachment otherwise), nosniff and private no-cache; a message delete keeps the file but hides it, and an uploader who leaves loses download, edit and delete**

## Performance

- **Duration:** about 3 min
- **Started:** 2026-11-28T16:33:20Z
- **Completed:** 2026-11-28T16:36:15Z
- **Tasks:** 3
- **Files modified:** 5

## Accomplishments

- open_download asks policy.can_read_chat on every request, answers 404 for unknown, unsent, deleted-message and missing-blob files (os.stat in a thread before the response), 403 for non-members.
- Endpoint builds the disposition itself with filename*=UTF-8'' plus quote(name, safe=""), so CR, LF, quote and semicolon cannot reach the header.
- No production change needed for Task 3: the plan 02 FK action and the Phase 3 edit/delete policies already gave the required behaviour; 4 new tests prove it.
- Falsifiability proven (K020): removing can_read_chat, dropping the message_seq check, dropping the stat, turning fk_attachments_message into CASCADE, and typing the path id as plain int each fail a test.
- Whole backend suite 455 passed; ruff and mypy clean.

## Task Commits

1. **Task 1: Policy-checked download with a hand-built Content-Disposition, nosniff and no-cache** - 3730df8 (feat)
2. **Task 2: Download access matrix and attachment-route id bounds** - 9b3efda (test)
3. **Task 3: Message delete keeps the file; an uploader who leaves loses access** - fa691a8 (test)

**Plan metadata:** recorded in the docs(05-12) commit that holds this file.

_Tasks 2 and 3 are tdd: Task 1 already implemented the rules, so the tests passed on first run; the mutation runs above are the RED evidence._

## Files Created/Modified

- backend/app/services/attachment.py - INLINE_IMAGE_TYPES, open_download
- backend/app/api/v1/endpoints/attachments.py - GET /{attachment_id}/file
- backend/tests/test_api/test_attachments.py - download headers and access matrix
- backend/tests/test_api/test_id_bounds.py - upload and download id bounds
- backend/tests/test_api/test_attachment_access.py - delete-keeps-file and lost-access tests

## Decisions Made

- Cache-Control: private, no-cache on downloads (plan discretion).
- Existing carol and carol_client conftest fixtures serve as the third user instead of creating one in the test file.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Minor] Reused the carol fixtures instead of creating a third user in test_attachment_access.py**
- **Found during:** Task 3
- **Issue:** The plan said to create a third user with user_repository.create; conftest already provides carol and carol_client.
- **Fix:** Used the fixtures (K009, no duplicate setup).
- **Files modified:** backend/tests/test_api/test_attachment_access.py

---

**Total deviations:** 1 minor. **Impact on plan:** none. No migration was added in this plan, so the Phase 6 migrations 0007 and 0008 in the base commit cause no renumbering.

## Issues Encountered

None

## User Setup Required

None - no external service configuration required.

## Known Stubs

None. The stored mime is still the application/octet-stream placeholder set by plan 02, so nothing is served inline until plan 03 stores the sniffed type; this is the planned order, not a stub in this plan.

## Threat Flags

None - the new route is the one in the plan's threat register (T-05-01, T-05-04, T-05-06, T-05-11).

## Next Phase Readiness

- Plan 03 can store the sniffed type; INLINE_IMAGE_TYPES then governs inline serving.
- Plan 13 can link the download URL from the frontend.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*

## Self-Check: PASSED

All five files exist; commits 3730df8, 9b3efda and fa691a8 are ancestors of HEAD.
