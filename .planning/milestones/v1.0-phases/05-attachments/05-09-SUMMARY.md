---
phase: 05-attachments
plan: 09
subsystem: ui
tags: [react, typescript, attachments, paste, drag-and-drop, vitest]

requires:
  - phase: 05-attachments
    provides: useUpload hook with attach, discard and the size pre-check (plans 07 and 08), Composer chip
provides:
  - useUpload.attachFiles with the one-file rule
  - Composer paste handler and the pasted-name rule
  - ChatPage drop zone with a depth-counted dashed overlay
  - AppLayout window guard that cancels file dragover and drop
affects: [05-10]

actuals:
  tokens: 4933
  tasks: 2
  commits: 4
plan_head_before: 417afa946299f4ebd7369c50e49c1ed5fff2068c
plan_head_after: e08699c7a6a548b36d461f28b0501b65f6b348f0

tech-stack:
  added: []
  patterns: [one attachFiles entry point shared by paste and drop, window-level default cancel for file drags mounted once in the app shell]

key-files:
  created: []
  modified:
    - frontend/src/chats/useUpload.ts
    - frontend/src/chats/useUpload.test.ts
    - frontend/src/components/Composer.tsx
    - frontend/src/components/Composer.test.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/components/AppLayout.tsx
    - frontend/src/components/AppLayout.test.tsx

key-decisions:
  - "Drop zone root became a <section aria-label=\"Chat\">: Biome a11y rejects drag handlers on a bare div and role=presentation, region or group; K025 forbids a suppression"
  - "Overlay is shown only while dropping is active, so entering edit mode cannot leave a stale overlay"
  - "Paste handler inline on the textarea (single use), pastedName module-level in Composer.tsx"

requirements-completed: [ATT-02, ATT-03, ATT-04]

coverage:
  - id: D1
    description: "Pasting one file into the message input attaches it with no text inserted; text-only pastes and pastes while editing stay native"
    requirement: ATT-02
    verification:
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#Composer paste attaches a pasted file, prevents the default and inserts no text"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#Composer paste leaves a paste that carries a file native while editing"
        status: pass
    human_judgment: true
    rationale: "OS clipboards and office apps cannot be reproduced in jsdom; the end-of-phase browser check records what a spreadsheet paste does"
  - id: D2
    description: "Generic or empty pasted names become pasted-YYYY-MM-DD-HH-mm-ss.<ext> from local time; every other name is kept"
    requirement: ATT-02
    verification:
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#Composer paste names a pasted image.png from the local clock, keeping type and bytes"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#Composer paste keeps every other name exactly"
        status: pass
    human_judgment: false
  - id: D3
    description: "More than one file, or any file while one is pending, shows 'Attach one file per message' and leaves the pending upload as it was"
    requirement: ATT-03
    verification:
      - kind: unit
        ref: "frontend/src/chats/useUpload.test.ts#attachFiles refuses a file while one is pending and leaves the pending upload as it was"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage drop refuses two dropped files with the one-file text and posts nothing"
        status: pass
    human_judgment: false
  - id: D4
    description: "A file drag over the open chat shows the dashed 'Drop file to attach' overlay and a drop attaches one file; the overlay does not flicker over child elements; no overlay or drop while editing or with no composer"
    requirement: ATT-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage drop keeps the overlay while the pointer crosses child elements"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage drop uploads a single dropped file and hides the overlay"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage edit turns dropping off while a message is edited"
        status: pass
    human_judgment: true
    rationale: "Native OS drag-and-drop cannot be driven in jsdom; overlay look and flicker need a real browser"
  - id: D5
    description: "A window handler cancels the browser default for file dragover and drop anywhere, so a stray drop never opens the file"
    requirement: ATT-03
    verification:
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#AppLayout file drag guard cancels window dragover and drop that carry files"
        status: pass
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#AppLayout file drag guard stops guarding when the layout unmounts"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 09: Paste and drop attach Summary

**Files attach by paste and by drag-and-drop through one `attachFiles` one-file rule, generic pasted names become local-time `pasted-...` names, and a window guard stops stray drops from opening the file.**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-28T17:19:57Z
- **Completed:** 2026-11-28T17:26:00Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- `useUpload.attachFiles(files)`: an empty list does nothing, several files or any file while one is pending sets "Attach one file per message" and leaves the pending upload alone, one file goes to `attach` (so the size pre-check, abort and discard from plan 08 apply).
- Composer `onPaste`: a clipboard with files is default-prevented and attached; text-only pastes and any paste while editing stay native. `pastedName` renames an empty or `image.<ext>` name (any case) to `pasted-YYYY-MM-DD-HH-mm-ss.<ext>` from the local clock, extension from the name, else the type subtype, else `bin`.
- ChatPage drop zone on the root column: file drags show a dashed `Drop file to attach` overlay (depth counter, no flicker over children), a drop attaches via `attachFiles`; off while editing or before the composer renders.
- AppLayout: one effect cancels window `dragover` and `drop` for file drags and removes the listeners on unmount.

## Task Commits

1. **Task 1: paste a file** - `2d6cecb` (test), `ccb3cad` (feat)
2. **Task 2: drop zone and window guard** - `101bfb4` (test), `e08699c` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `frontend/src/chats/useUpload.ts` - attachFiles and the Upload type
- `frontend/src/components/Composer.tsx` - pastedName and onPaste
- `frontend/src/pages/ChatPage.tsx` - drop zone handlers, overlay, section root
- `frontend/src/components/AppLayout.tsx` - window drag guard effect
- the four matching test files

## Decisions Made
See key-decisions. Mutation proof (K020): renaming every pasted file, dropping the case-insensitive flag, using a zero-based month, letting a file paste insert text, pasting while editing, allowing a second file, dropping the Files check, keeping the overlay or drop active in edit mode or with no composer, resetting depth to 0 on every leave, skipping the depth reset on drop, and removing either window listener or its cleanup each fail at least one test. RED was shown by the failing vitest runs (11 and 6 failures) before each GREEN commit; the format-based `tdd-red-evidence` classifier was not run, matching earlier plans of this phase.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Drop zone root is a labelled section, not a div**
- **Found during:** Task 2
- **Issue:** Biome `lint/a11y/noStaticElementInteractions` rejects drag handlers on a bare `div`; `role="presentation"` is not accepted, and `role="group"` or `role="region"` trip `useSemanticElements` or `noRedundantRoles`. K025 forbids a lint suppression.
- **Fix:** root element is `<section aria-label="Chat" className="relative flex h-full flex-col">`.
- **Files modified:** frontend/src/pages/ChatPage.tsx
- **Verification:** `npm --prefix frontend run lint` clean, full suite 349 passed
- **Committed in:** e08699c

**2. [Phase base] Migration numbering**
- Not applicable: this plan touches only the frontend, so the 0007 and 0008 migrations on the base commit did not affect it.

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** root tag and an accessible name only; behavior as planned.

## Issues Encountered
None

## Known Stubs
None.

## Pending Human Checks
Per `human_verify_mode: end-of-phase`, the two `<human-check>` blocks are left for the verifier and were not run here (no browser session): paste a screenshot, a copied file and spreadsheet cells into the input and record what the spreadsheet paste does (T-05-22); drag a file over list and composer, drop on the sidebar, and drag during an edit on the compose stack at http://localhost:8081.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
All three attach paths (button, paste, drop) share `useUpload.attach` limits. Plan 05-10 can build on the composer with no further upload plumbing.

## Self-Check: PASSED

- Modified files exist; commits 2d6cecb, ccb3cad, 101bfb4, e08699c are ancestors of HEAD.
- Acceptance greps: `Attach one file per message` 1 in useUpload.ts, `onPaste` 1 and `pasted-` 1 in Composer.tsx, `Drop file to attach` 1 in ChatPage.tsx, `dragover` 2 in AppLayout.tsx; labels present in frontend/dist/assets.
- `npm --prefix frontend test` 349 passed, lint clean, build succeeds.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
