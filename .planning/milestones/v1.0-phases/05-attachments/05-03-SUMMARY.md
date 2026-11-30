---
phase: 05-attachments
plan: 03
subsystem: api
tags: [fastapi, attachments, upload, magic-bytes, content-disposition, limits]

requires:
  - phase: 05-attachments
    provides: upload route, attachment_service and INLINE_IMAGE_TYPES download rule (plans 02 and 12)
provides:
  - sniff_image, store_blob, UploadTooLarge, clean_name in app/services/attachment.py
  - upload stores the sniffed type and cleaned name; 413 with the D-04 texts
affects: [05-04, 05-13]

actuals:
  tokens: 4635
  tasks: 2
  commits: 5
plan_head_before: c5c73058f24ee738f7b687d962d2770b61cd6c77
plan_head_after: 6c6e3fce46c1f1c8a0cfcd7ecdfaa6614b5a44b6

tech-stack:
  added: []
  patterns: [bounded chunked copy in a worker thread that unlinks its own partial blob, type decided from the first bytes only]

key-files:
  created:
    - backend/tests/test_services/test_attachment.py
  modified:
    - backend/app/services/attachment.py
    - backend/tests/test_api/test_attachments.py

key-decisions:
  - "store_blob opens dest inside the with block and unlinks only inside it, so an existing blob (FileExistsError) is never deleted"
  - "413 texts are literal 3 MB and 20 MB whatever the settings say, as the plan specifies"

requirements-completed: [ATT-01, ATT-04, ATT-05, ATT-09]

coverage:
  - id: D1
    description: "Stored type follows the first bytes: PNG, JPEG, GIF, WebP inline; BMP, TIFF, ICO, HEIC, AVIF, SVG stored with their type and served as attachment; declared type or extension never makes a raster type"
    requirement: ATT-09
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_attachment.py (sniff_image tests)"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py#test_the_stored_type_follows_the_bytes_and_only_four_raster_types_are_inline"
        status: pass
    human_judgment: false
  - id: D2
    description: "Limits are binary and inclusive (3,145,728 image, 20,971,520 file); a refused upload answers 413 with the D-04 text and leaves no blob and no row; at most limit plus one chunk is read"
    requirement: ATT-05
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_attachment.py (store_blob boundary and cleanup tests)"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py (413 image and file tests)"
        status: pass
    human_judgment: false
  - id: D3
    description: "0-byte file accepted with size 0; names lose path parts and control characters and are capped at 255 code points; filename* percent-encodes non-ASCII, spaces, quotes and semicolons"
    requirement: ATT-04
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_attachment.py#test_a_name_loses_path_parts_and_control_characters_and_nothing_else"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachments.py (empty file, cleaned name, percent-encoded name tests)"
        status: pass
    human_judgment: false
  - id: D4
    description: "Stored-XSS safety of served files in a real browser (inline raster only, nosniff, attachment for the rest)"
    requirement: ATT-09
    verification: []
    human_judgment: true
    rationale: "Browser behaviour is checked in the phase UAT"

duration: 5min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 03: Magic-byte classification and upload limits Summary

**Uploads are typed from their first bytes (PNG/JPEG/GIF/WebP inline; BMP, TIFF, ICO, HEIC, AVIF, SVG download-only), copied in 64 KiB chunks with the 3 MiB image and 20 MiB file limits enforced at the exact byte, answering 413 with the D-04 texts and leaving no blob, with path-free control-free names**

## Performance

- **Duration:** about 5 min
- **Started:** 2026-11-28T16:37:00Z
- **Completed:** 2026-11-28T16:42:00Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- sniff_image decides the image type from signatures only (BMP needs a valid DIB header size, ICO a non-zero image count, HEIF/AVIF an ftyp brand); the name or declared type only ever yields SVG
- store_blob counts while it writes, raises UploadTooLarge as soon as the count passes the limit, reads at most one chunk past it and unlinks its own partial file on any failure
- clean_name keeps the last path part (both separators), drops control characters and caps at 255 code points
- AttachmentService.upload uses all three; plan 02's plain copy is gone; 413 texts match the client's
- Full backend suite: 524 passed; ruff and mypy clean

## Task Commits

1. **Task 1 RED** - `67e2ce2` (test); literal boundary counts - `4d7ddf4` (test)
2. **Task 1 GREEN** - `aa3989c` (feat)
3. **Task 2 RED** - `ecc8a28` (test, 14 assertion failures)
4. **Task 2 GREEN** - `6c6e3fc` (feat)

**Plan metadata:** docs commit follows this summary.

## TDD Gate Compliance

- Task 1 RED: collection failed with `ImportError: cannot import name 'UploadTooLarge'` because the functions did not exist yet. That is a load failure, not an assertion failure; no stubs were added to turn it into one. Semantic assessment: the tests name only behaviors that were absent, so GREEN was still authorized by the plan.
- Task 2 RED: 14 failed on assertions (stored mime `application/octet-stream`, missing `detail` on a 201, uncleaned name) and 19 passed.
- Mutations checked (K020) on the pure functions: `>` to `>=` in the limit check (2 fail), dropped DIB-size condition (2 fail), dropped unlink (3 fail), declared type deciding a raster image (initially 0 fail, so a test was added; now 1 fails).

## Files Created/Modified

- `backend/app/services/attachment.py` - sniff_image, store_blob, UploadTooLarge, clean_name, upload wired to them
- `backend/tests/test_services/test_attachment.py` - unit tests per signature, both boundaries, cleanup, names
- `backend/tests/test_api/test_attachments.py` - stored type, 413, disposition and name tests through the API

## Decisions Made

- dest is opened in the `with` and the unlink lives inside it, so a pre-existing blob is never removed by a FileExistsError
- `dest.parent.mkdir` moved into store_blob from plan 02's removed helper, so a fresh UPLOAD_DIR still works

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Test input for control characters and quotes**
- **Found during:** Task 2
- **Issue:** httpx encodes a newline as %0A and a double quote as %22 in a multipart filename, so the plan's names "../evil\n.txt" and 'résumé 1;"x".pdf' never reach the server as written
- **Fix:** the name tests post a raw multipart body (`upload_with_raw_name`); the control character is a tab instead of a newline, quotes are backslash-escaped in the header
- **Files modified:** backend/tests/test_api/test_attachments.py
- **Commit:** ecc8a28

**2. [Rule 2 - Missing coverage] Added a store_blob test for a declared image type**
- **Found during:** Task 1 mutation check
- **Issue:** letting the declared type decide a raster image passed the suite
- **Fix:** `test_a_declared_image_type_never_makes_other_bytes_an_image`
- **Commit:** aa3989c

**3. [Task 1 acceptance] Literal byte counts**
- The criteria grep for 3145729 and 20971521; refusal tests were rewritten from `LIMIT + 1` to the literals
- **Commit:** 4d7ddf4

---

**Total deviations:** 3 (1 bug in plan test input, 1 missing coverage, 1 acceptance literal)
**Impact on plan:** no production behavior changed from the plan. The plan's migration-number note does not apply: this plan adds no migration.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Server half of ATT-05 and ATT-09 is done. Plan 06 (nginx body cap) and the client-side limits still need to match the 3 MB and 20 MB texts.

## Self-Check: PASSED

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
