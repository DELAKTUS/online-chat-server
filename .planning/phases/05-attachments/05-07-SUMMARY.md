---
phase: 05-attachments
plan: 07
subsystem: ui
tags: [react, typescript, attachments, upload, composer, vitest]

requires:
  - phase: 05-attachments
    provides: typed client with POST /api/v1/attachments, AttachmentView and formatSize, attachment rendering in message rows (plan 13)
provides:
  - useUpload(chatId) hook: pending upload state, attach, setComment, take, error
  - Composer Attach button, pending chip with comment input, D-15 layout, role=alert error line
  - ChatPage sends attachment_id and comment with the message
affects: [05-08, 05-09, 05-10]

actuals:
  tokens: 4900
  tasks: 2
  commits: 2
plan_head_before: 847fc0b51f0c51e2c1f047d0d242f4b1d65a3171
plan_head_after: a47060a

tech-stack:
  added: []
  patterns: [upload state owned by a ChatPage hook and passed to Composer as one prop, multipart body via bodySerializer returning FormData]

key-files:
  created:
    - frontend/src/chats/useUpload.ts
    - frontend/src/chats/useUpload.test.ts
  modified:
    - frontend/src/state/chatStore.ts
    - frontend/src/components/Composer.tsx
    - frontend/src/components/Composer.test.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx

key-decisions:
  - "Pending upload lives in useUpload(chatId) called by ChatPage, not in Composer, so the drop zone (plan 09) and the chip share it"
  - "Attach is disabled while editing, because the chip is hidden in edit mode (D-28)"
  - "D-15 / S-29 scroll rule needs no code: react-virtuoso 4.18.24 re-sticks a bottom reader on VIEWPORT_HEIGHT_DECREASING and leaves a scrolled-up reader alone"

requirements-completed: [ATT-01, ATT-04, ATT-09, UI-06]

coverage:
  - id: D1
    description: "Attach picks one file (no accept, no multiple), uploads it at once through the typed client as multipart, and a chip shows name, size and Uploading… until the upload answers"
    requirement: ATT-01
    verification:
      - kind: integration
        ref: "frontend/src/pages/ChatPage.test.tsx#uploads from Attach, sends the attachment with a comment and no text, and shows the file box"
        status: pass
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#posts once to /api/v1/attachments with chat_id and the File in the serialized form"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#disables Attach while a file is pending, and the picker has neither accept nor multiple"
        status: pass
    human_judgment: false
  - id: D2
    description: "Send is disabled while the upload runs and enabled with an empty textarea once finished; Enter in the comment input sends, Shift+Enter does not; a send without attachment keeps the old body"
    requirement: UI-06
    verification:
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#shows the name, the size and Uploading… and disables Send even with text"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#enables Send with an empty textarea once the upload finished"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#sends on Enter in the comment input but not on Shift+Enter"
        status: pass
    human_judgment: false
  - id: D3
    description: "A failed upload drops the chip and shows its error once as a red role=alert line; the next attach or send clears it"
    requirement: ATT-04
    verification:
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#drops the pending upload and sets the error on a 500"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#renders the upload error once as an alert"
        status: pass
    human_judgment: false
  - id: D4
    description: "Composer block stacks typing line, Reconnecting bar, pending chip with comment input, then the bar with the Attach toolbar and Replying-to chip"
    requirement: UI-06
    verification:
      - kind: integration
        ref: "frontend/src/pages/ChatPage.test.tsx#stacks the typing line, the reconnecting bar, the chip and the bar"
        status: pass
    human_judgment: false
  - id: D5
    description: "Image box, download box and scroll behaviour as the chip shows and hides (bottom reader stays at bottom, scrolled-up view does not jump)"
    requirement: ATT-09
    verification: []
    human_judgment: true
    rationale: "Image layout, new-tab and download behavior and scroll position need a real browser; the human approved the Task 1 slice at the tracer gate on 2026-11-28"

duration: 8min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 07: Composer Attach and Upload Summary

**Attach button uploads one file as multipart through the typed client into a chip with a comment input; Send posts attachment_id and comment, and the sent row renders the image or download box.**

## Performance

- **Duration:** about 8 min of commit span for the plan (plus the tracer gate wait)
- **Completed:** 2026-11-28
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- useUpload(chatId) holds the pending upload, aborts on unmount, ignores aborted answers, and exposes take() for the send path
- Composer renders Attach, the chip (name, size, Uploading…), the Comment (optional) input, and the red role=alert error line in the D-15 order
- ChatPage posts attachment_id and comment only when an upload was taken, so earlier exact-body and retry assertions hold; a failed send keeps both on the pending message for Retry
- Task 2 tests prove the chip states, Send rules, comment Enter, alert, reply+chip, Attach disabling and the picker attributes

## Task Commits

1. **Task 1: Tracer, Attach to image or file box in the sent row** - `1092ebc` (feat)
2. **Task 2: Chip states, Send rules, alert line, layout proven by tests** - `a47060a` (test)

**Plan metadata:** see the docs(05-07) commit.

## Files Created/Modified
- `frontend/src/chats/useUpload.ts` - upload hook (new)
- `frontend/src/chats/useUpload.test.ts` - hook tests, form inspected through a client.POST spy (new)
- `frontend/src/state/chatStore.ts` - PendingMessage gains attachment_id, comment
- `frontend/src/components/Composer.tsx` - Attach, chip, comment input, toolbar layout, alert line
- `frontend/src/components/Composer.test.tsx` - stub upload helper, attachment describe block
- `frontend/src/pages/ChatPage.tsx` - useUpload wiring, send/post carry the attachment
- `frontend/src/pages/ChatPage.test.tsx` - tracer test and the D-15 stacking test

## Decisions Made
- State owner and scroll-rule decisions as listed in key-decisions; no new scroll code
- The client sends the comment as typed; the server trims it (D-07)

## Deviations from Plan

**1. [Rule 3 - Blocking] Attach disabled while editing**
- **Found during:** Task 1
- **Issue:** The chip is hidden in edit mode (D-28), so an upload started then would be invisible
- **Fix:** Attach button is disabled when editing; plan 10 may revisit
- **Files modified:** frontend/src/components/Composer.tsx
- **Commit:** 1092ebc

**2. [Test helper] renderChat gained a sixth `upload` handler parameter; the top-level beforeEach in ChatPage.test.tsx also resets `typing: {}`**
- **Found during:** Task 1
- **Fix:** needed for the tracer and stacking tests
- **Files modified:** frontend/src/pages/ChatPage.test.tsx
- **Commit:** 1092ebc

**3. [K020 - RED impossible] Task 2 tests pass on first run**
- **Found during:** Task 2
- **Issue:** Task 1 already delivered the behavior, so a RED step cannot exist. Mutation checks were run instead and each test failed on its mutation, then the source was restored: Send ignores running upload, drop Enter on comment input, error without role alert, Attach not disabled while pending, accept added, multiple added, no Uploading… label, 500 keeps pending, attach keeps old error, take keeps pending, take keeps error. The take-keeps-error mutation first survived, so the test "take returns null and clears the error when nothing is pending" was added and then failed under that mutation.
- **Task 1 mutation check:** moving the Reconnecting… bar below Composer makes the "stacks the typing line" test fail
- **Files modified:** frontend/src/chats/useUpload.test.ts
- **Commit:** a47060a

**4. [Plan wording] Migration baseline** - none: this plan is frontend only, so the Phase 6 migrations 0007 and 0008 in the base do not affect it.

---

**Total deviations:** 3 auto-fixed/recorded (1 Rule 3, 1 test helper, 1 K020 mutation substitution)
**Impact on plan:** none on scope.

## Issues Encountered
None. Biome flagged one formatting error in the new tests; fixed with `biome check --write`.

## Verification
- `npm --prefix frontend test`: 24 files, 312 tests passed
- `npm --prefix frontend run lint`: clean; `npm --prefix frontend run build`: built, labels Attach, Uploading…, Comment (optional) present in dist/assets
- Human browser check of Task 1 on http://localhost:8081: approved

## Known Stubs
None.

## User Setup Required
None. The demo account p5demo with room p5-demo on the verification stack belongs to the human check and was left in place.

## Next Phase Readiness
Plans 08 to 10 can add the x control and size pre-check, paste and drop, and emoji picker and edit mode on top of useUpload and the Composer chip.

## Self-Check: PASSED
- useUpload.ts, useUpload.test.ts, Composer.tsx, Composer.test.tsx present; commits 1092ebc and a47060a are in HEAD ancestry.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
