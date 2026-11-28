---
phase: 03-message-actions-and-history
plan: 05
subsystem: ui
tags: [react, openapi-typescript, vitest, message-row]
requires:
  - phase: 03-message-actions-and-history
    provides: reply_to, reply_to_seq, edited_at and snippet on the Message wire shape (plan 01)
provides:
  - regenerated frontend/src/api/schema.d.ts with MessageQuote, TypingStarted, ClientMessage
  - MessageRow reply header, gray quote line, deleted note and gray (edited) mark
affects: [03-06, 03-08, 03-09]
actuals:
  tokens: 9000
  tasks: 2
  commits: 3
plan_head_before: 44a05799cc320572f6ca4ca7effaebdf3be71e47
plan_head_after: 73e30a8471811808a335dcfab4ed5334e4c6552f
tech-stack:
  added: []
  patterns: [one local nameOf for row author and quoted author, React text nodes only for user strings]
key-files:
  created: []
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/components/MessageRow.tsx
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/ws/events.test.ts
    - frontend/src/ws/socket.test.ts
key-decisions:
  - "Quote line is a gray one-line div with no handler, border or card (D-15, S-22)"
  - "Name rule extracted to a local nameOf because the row author and the quoted author both need it (K008)"
requirements-completed: [MSG-03, MSG-04]
coverage:
  - id: D1
    description: "Reply row shows 'replied to <name>:' header and the quoted first line from the live original"
    requirement: MSG-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#shows the quote of a live original and the deleted note of a deleted one"
        status: pass
    human_judgment: false
  - id: D2
    description: "Reply to a deleted original shows 'replied:' header and '> message deleted'"
    requirement: MSG-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#shows the quote of a live original and the deleted note of a deleted one"
        status: pass
    human_judgment: false
  - id: D3
    description: "Gray (edited) after the text only when edited_at is set, never after header or quote"
    requirement: MSG-04
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#shows a gray (edited) after the text only when edited_at is set"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#puts (edited) after the text of a reply, not after the header or quote"
        status: pass
    human_judgment: false
  - id: D4
    description: "Quote and text render as plain text; markup creates no element"
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#renders markup in a snippet as plain text"
        status: pass
    human_judgment: false
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 3 Plan 05: Reply and Edited Rendering Summary

**SPA renders replies as header, gray quote line and text (or "message deleted") and a server-driven gray "(edited)" mark, on regenerated OpenAPI types**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T02:42:00Z
- **Completed:** 2026-11-28T02:44:30Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- `npm run gen:api` regenerated `schema.d.ts`: Message gains edited_at, reply_to_seq, reply_to, snippet; MessageQuote, TypingStarted, ClientMessage present.
- `MessageRow` shows "[HH:MM] carol replied to bob:", "> <snippet>", then the text; with the original deleted "[HH:MM] carol replied:" and "> message deleted". Viewer reads "You replied to You:".
- Gray "(edited)" follows the text only when `edited_at` is non-null; clients never set it.
- Quote, text and names are React text nodes; a snippet with markup renders literally with no element created.

## Task Commits

1. **Task 1: regenerated types and reply row (tracer)** - `c1e40a0` (feat)
2. **Task 2: edited mark and plain-text quotes (TDD)** - `5c9a3c1` (test, RED: 2 failing), `73e30a8` (feat, GREEN)

## Files Created/Modified
- `frontend/src/api/schema.d.ts` - regenerated from the backend OpenAPI
- `frontend/src/components/MessageRow.tsx` - reply header, quote line, deleted note, (edited)
- `frontend/src/pages/ChatPage.test.tsx` - reply and edit tests; message helper matches the wire
- `frontend/src/ws/events.test.ts`, `frontend/src/ws/socket.test.ts` - typed fixtures gain the new fields

## Decisions Made
- Quote is a plain gray div, no click handler (D-15); one local `nameOf` serves both the row author and quoted author.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Row shape is fixed for the menu (06), edit (08) and delete (09) plans. Tracer verified end to end: backend ws tests, gen:api, vitest (145 passed), lint and build exit 0; the built bundle holds every label.

## Self-Check: PASSED
