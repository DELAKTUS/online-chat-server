---
phase: 05-attachments
plan: 08
subsystem: ui
tags: [react, typescript, attachments, upload, abort, vitest]

requires:
  - phase: 05-attachments
    provides: DELETE /api/v1/attachments/{attachment_id} (plan 05), useUpload hook and Composer chip (plan 07)
provides:
  - useUpload.discard: aborts a running upload or deletes a finished unsent one
  - abort and reset of a running upload on chat switch and unmount
  - client size pre-check and 413 mapping with the D-04 texts
  - Composer chip x button labelled Discard attachment and the comment byte check
affects: [05-09, 05-10]

actuals:
  tokens: 3497
  tasks: 2
  commits: 4
plan_head_before: 5154f2535aa686319ccbd34f6b7b762e6e79b64e
plan_head_after: 763a928f7b7250e53b5b3cdcd26c3b0a78876b2d

tech-stack:
  added: []
  patterns: [the running AbortController lives in state so an effect cleanup aborts it on chat switch, replacement and unmount]

key-files:
  created: []
  modified:
    - frontend/src/chats/useUpload.ts
    - frontend/src/chats/useUpload.test.ts
    - frontend/src/components/Composer.tsx
    - frontend/src/components/Composer.test.tsx

key-decisions:
  - "Running AbortController held in state, not a ref: Biome's useExhaustiveDependencies rejects a chatId-keyed cleanup that never reads chatId, and K025 forbids suppressing it"
  - "Image check runs before the file limit, matching the server, so an image over 20 MB reads 'is an image larger than 3 MB'"
  - "A 413 shows error.detail only when it is a string; any other 413 body (nginx page, array detail) shows the 20 MB text for the file"
  - "Comment byte check blocks Send only outside edit mode, because the chip and comment input are hidden while editing"

requirements-completed: [ATT-01, ATT-04, ATT-05]

coverage:
  - id: D1
    description: "The x on the chip aborts a running upload with no error, or deletes a finished unsent upload at once"
    requirement: ATT-04
    verification:
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#discard while the upload runs aborts it, clears pending and shows no error"
        status: pass
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#discard after the upload sends one DELETE for the attachment and clears pending"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#calls discard once from the chip's Discard attachment button"
        status: pass
    human_judgment: false
  - id: D2
    description: "A chat switch or leaving the page aborts a running upload and clears the chip and error"
    requirement: ATT-01
    verification:
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#aborts a running upload and clears pending and error when the chat changes"
        status: pass
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#aborts a running upload on unmount"
        status: pass
    human_judgment: false
  - id: D3
    description: "Oversized files are refused before any request and a 413 maps to the D-04 texts"
    requirement: ATT-05
    verification:
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#refuses an image over 3 MB before any request and uploads one of exactly 3 MB"
        status: pass
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#maps a 413 answer without a JSON body to the 20 MB text for the file"
        status: pass
    human_judgment: false
  - id: D4
    description: "A trimmed comment over 3,072 bytes shows 'Comment is too long (max 3 KB)' and disables Send"
    requirement: ATT-05
    verification:
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#shows a red comment error and disables Send above 3,072 bytes after trimming"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 08: Upload lifecycle and refusal texts Summary

**The chip's x cancels or deletes the pending upload, a chat switch never carries one along, and oversized files, 413 answers and oversized comments show the D-04 and D-07 texts in the one alert line.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T17:15:21Z
- **Completed:** 2026-11-28T17:19:19Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- `useUpload.discard()` aborts a running upload (no error shown) or sends `DELETE /api/v1/attachments/{id}` for a finished unsent one and ignores its result.
- A chat change resets pending and error and aborts the running request; unmount aborts too; late answers for the old chat are ignored.
- `attach` refuses an image over 3,145,728 bytes or any file over 20,971,520 bytes before any request, with the D-04 texts; a 413 shows its JSON detail or the 20 MB text.
- Composer: chip button `Discard attachment`, and a trimmed comment over 3,072 UTF-8 bytes shows `Comment is too long (max 3 KB)` and disables Send.

## Task Commits

1. **Task 1: chip x and aborts** - `dff72f9` (test), `f1a08cc` (feat)
2. **Task 2: size pre-check, 413 mapping, comment check** - `89d8f79` (test), `763a928` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `frontend/src/chats/useUpload.ts` - discard, chat-switch reset and aborts, size pre-check, 413 mapping
- `frontend/src/chats/useUpload.test.ts` - tests for each rule
- `frontend/src/components/Composer.tsx` - Discard attachment button, comment byte check
- `frontend/src/components/Composer.test.tsx` - button and comment-check tests; idleUpload gains discard

## Decisions Made
See key-decisions. Mutation proof (K020): skipping the reset on chat change, dropping the aborted guard in catch, `>=` on either limit, checking the file limit before the image limit, dropping the 413 mapping and dropping the comment trim each fail at least one test.

## Deviations from Plan

None - plan executed exactly as written. The abort mechanism moved from a ref to state (see key-decisions) to satisfy Biome without a suppression; behavior matches the plan.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Upload lifecycle complete on the client; the drop zone and paste plans can call `upload.attach` and inherit the pre-check, abort and discard behavior.

## Self-Check: PASSED

- Files modified exist; commits dff72f9, f1a08cc, 89d8f79, 763a928 are ancestors of HEAD.
- Acceptance greps: `client.DELETE` 1, `Discard attachment` 1, image text 1, 20 MB text 1, comment text 1; all three labels present in frontend/dist/assets.
- `npm --prefix frontend test` 326 passed, lint clean, build succeeds.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
