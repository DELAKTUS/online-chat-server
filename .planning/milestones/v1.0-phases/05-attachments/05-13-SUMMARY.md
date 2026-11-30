---
phase: 05-attachments
plan: 13
subsystem: ui
tags: [react, typescript, attachments, openapi-typescript, vitest]

requires:
  - phase: 05-attachments
    provides: Attachment on every Message, download route serving four raster types inline (plans 02, 05, 11, 12)
provides:
  - regenerated frontend API types (attachment routes, Attachment schema, Message.attachment)
  - AttachmentView (image box, flat file box) and formatSize
  - MessageRow renders the attachment under the message line on history and live events
affects: [05-07, 05-08, 05-09, 05-10]

actuals:
  tokens: 4636
  tasks: 2
  commits: 2
plan_head_before: de318c8d7a5a3dbcbfd3864067703e28bb1d9139
plan_head_after: d7aa583df165866b9a59004b7e68b1f24ffe3071

tech-stack:
  added: []
  patterns: [React-text-only rendering of names and comments, fixed-height image box so late image loads do not shift the list]

key-files:
  created:
    - frontend/src/components/AttachmentView.tsx
    - frontend/src/components/AttachmentView.test.tsx
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/components/MessageRow.tsx
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/chats/messages.test.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/ws/socket.test.ts

key-decisions:
  - "AttachmentView lives in src/components (flat layout), not components/attachments/"
  - "Inline images are png, jpeg, gif, webp; SVG and everything else get the flat download box"

requirements-completed: [ATT-04, ATT-09]

coverage:
  - id: D1
    description: "Raster image attachment renders in a 240 px high, 360 px wide box, alt = file name, link opens new tab with rel noreferrer"
    requirement: ATT-09
    verification:
      - kind: unit
        ref: "frontend/src/components/AttachmentView.test.tsx#shows a png as an image in a 240 px box that opens in a new tab"
        status: pass
      - kind: integration
        ref: "frontend/src/pages/ChatPage.test.tsx#shows a file box with a download link and an image with its file name as alt"
        status: pass
    human_judgment: false
  - id: D2
    description: "Non-image and SVG attachments render as a flat bordered box with name, binary-unit size, comment and Download link"
    requirement: ATT-09
    verification:
      - kind: unit
        ref: "frontend/src/components/AttachmentView.test.tsx#shows %s as a flat box with name, size, comment and a download link"
        status: pass
      - kind: unit
        ref: "frontend/src/components/AttachmentView.test.tsx#formatSize"
        status: pass
    human_judgment: false
  - id: D3
    description: "Comment line shown only when a comment exists; attachment-only row reads [HH:MM] Name: then the view"
    requirement: ATT-04
    verification:
      - kind: unit
        ref: "frontend/src/components/AttachmentView.test.tsx#shows no comment line for a null comment on %s"
        status: pass
    human_judgment: false
  - id: D4
    description: "Image box keeps its 240 px height before the image loads (no list shift); jsdom has no layout"
    requirement: ATT-09
    verification: []
    human_judgment: true
    rationale: "Layout shift needs a real browser; covered by the end-of-phase browser check (backstop truth)"

duration: 3 min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 13: Attachment rendering in message rows Summary

**AttachmentView renders raster images in a fixed 240 px box and every other file as a flat download box, wired into MessageRow for history and live messages from regenerated API types.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T17:02:47Z
- **Completed:** 2026-11-28T17:05:15Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- `gen:api` regenerated `schema.d.ts` with the attachment routes, `Attachment` and the required `Message.attachment`.
- `AttachmentView`: png/jpeg/gif/webp in a `h-[240px] max-w-[360px]` box with `object-contain` and no width or height (never scaled up); everything else (SVG included) a `border border-line` box with name, size, optional "comment: text", "Download" link.
- `MessageRow` renders the view after the body in both the plain and reply branches.
- Tests: component tests plus a ChatPage history test; all pass the K020 mutation check (SVG inline, null-comment guard, decimal units, box height, rel noreferrer each break a test).

## Task Commits

1. **Task 1: Regenerated types and the image or file box in every message row** - `2b8a4bf` (feat)
2. **Task 2: Image box, file box and size format, each proven by a test** - `d7aa583` (test)

## Files Created/Modified
- `frontend/src/components/AttachmentView.tsx` - image box or flat file box, `formatSize`
- `frontend/src/components/AttachmentView.test.tsx` - 12 tests
- `frontend/src/components/MessageRow.tsx` - renders AttachmentView
- `frontend/src/api/schema.d.ts` - regenerated
- `frontend/src/pages/ChatPage.test.tsx`, `chats/messages.test.ts`, `ws/events.test.ts`, `ws/socket.test.ts` - fixtures gain `attachment: null`; ChatPage gains the PDF and PNG history test

## Decisions Made
None beyond the plan: flat component layout, inline set limited to the four raster types.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] membership.revoked fixture lacked required cause**
- **Found during:** Task 1 (npm run build type-check after gen:api)
- **Issue:** The base commit holds Phase 6 backend work, so the regenerated schema makes `cause` required on the revoked membership; `events.test.ts` line 390 no longer type-checked.
- **Fix:** fixture uses `{ chat_id: 7, cause: "left" }`, matching the asserted "You left #engineering-room" notice.
- **Files modified:** frontend/src/ws/events.test.ts
- **Committed in:** 2b8a4bf

**2. [Rule 3 - Blocking] MessageRow reply branch needs the narrowed variable**
- **Found during:** Task 1
- **Issue:** `confirmed` is not narrowed inside the reply branch; used `reply.attachment` there.
- **Committed in:** 2b8a4bf

**3. Task 2 TDD order**
- Task 2 is marked tdd, but AttachmentView already existed from Task 1, so the tests could not be RED first. K020 was satisfied by mutation proof instead: each rule mutated, the matching test failed, source restored.

---

**Total deviations:** 2 auto-fixed (2 blocking), 1 process note
**Impact on plan:** None on scope.

## Issues Encountered
None. The plan's migration-number caveat does not apply (frontend-only plan).

## Known Stubs
None.

## Threat Flags
None. Names and comments render as React text; links and image src point only at `/api/v1/attachments/{numeric id}/file`; new-tab link carries `rel="noreferrer"` (T-05-18, T-05-19).

## User Setup Required
None.

## Next Phase Readiness
Plan 05-07 can add the Attach button and send; created messages already render. Image box height is a backstop for the end-of-phase browser check.

## Verification
- `npm --prefix frontend test`: 23 files, 294 tests pass
- `npm --prefix frontend run lint`: clean; `run build`: clean; `Download` and `comment: ` present in dist/assets
- `grep -c '"/api/v1/attachments"' schema.d.ts` = 1; `h-[240px]` present in AttachmentView.tsx

## Self-Check: PASSED
- AttachmentView.tsx, AttachmentView.test.tsx exist; commits 2b8a4bf and d7aa583 are ancestors of HEAD.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
