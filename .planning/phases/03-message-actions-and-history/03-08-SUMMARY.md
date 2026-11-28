---
phase: 03-message-actions-and-history
plan: 08
subsystem: ui
tags: [react, websocket, tanstack-query, composer, radix]
requires:
  - phase: 03-message-actions-and-history
    provides: PATCH message route and message.updated event (plan 04), MessageActionsMenu and ComposerTarget reply (plan 06)
provides:
  - patchMessage cache writer and the message.updated event case
  - Edit item on the viewer's own rows
  - composer edit mode with chip, Save, draft set-aside and inline refusal text
affects: [03-09, 03-10, 03-11]
actuals:
  tokens: 5000
  tasks: 2
  commits: 4
plan_head_before: 0eeeff681b6a095b15eaf239d1478d1c608d955e
plan_head_after: b1f6750e19bc01435c355db4076feeb3ada4ecb9
tech-stack:
  added: []
  patterns: [derive composer state from the target prop during render, server-computed snippet copied into loaded quotes]
key-files:
  created: []
  modified:
    - frontend/src/chats/messages.ts
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/components/MessageActionsMenu.tsx
    - frontend/src/components/MessageRow.tsx
    - frontend/src/components/MessageList.tsx
    - frontend/src/components/Composer.tsx
    - frontend/src/components/Composer.test.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx
key-decisions:
  - "schema.d.ts needed no commit: gen:api output already matched the committed file (PATCH, DELETE, MessageUpdated and MessageDeleted present)"
  - "Refused saves show the server detail through errorMessage under the composer and keep edit mode and text"
  - "Edit chip close button is labelled Cancel edit"
requirements-completed: [MSG-04]
coverage:
  - id: D1
    description: "message.updated replaces the held row's text and edited_at, copies the event snippet and author into the quote of every loaded reply, never adds a row and never creates a cache for an uncached chat"
    requirement: MSG-04
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#patches the edited row and the quotes of loaded replies without reordering"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#updates quotes of an edited message the cache does not hold and adds no row"
        status: pass
    human_judgment: false
  - id: D2
    description: "Own messages list Reply then Edit, others only Reply; Edit loads the text with the Editing message chip, Save label and focus; Enter or Save PATCHes, the row shows (edited) and the draft returns; Esc or Cancel edit restores the draft"
    requirement: MSG-04
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage edit"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#Composer edit mode"
        status: pass
    human_judgment: false
  - id: D3
    description: "A refused save (404 after a delete) keeps the typed text and shows the server's reason; blank or over 3,072 bytes disables Save; Reply and Edit replace each other with the draft returned"
    requirement: MSG-04
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#keeps the edited text and shows the server's reason when the message was deleted"
        status: pass
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#disables Save for blank text and above 3,072 bytes"
        status: pass
    human_judgment: false
  - id: D4
    description: "On the compose stack, in two windows as two users, an edit shows the new text with a gray (edited) in both windows, the author's draft returns, and a loaded reply quotes the new first line"
    requirement: MSG-04
    verification: []
    human_judgment: true
    rationale: "Two-window live behaviour on the compose stack is the plan's human check, harvested at end of phase"
duration: 4 min
completed: 2026-11-28
status: complete
---

# Phase 3 Plan 08: Edit own messages in the composer Summary

**Edit item on the author's own rows opens composer edit mode (chip, Save, draft set aside) that PATCHes the message, and message.updated patches the row and every loaded quote of it in every tab.**

## Performance

- **Duration:** 4 min
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- `patchMessage` replaces the held row and copies the server-computed snippet and author into loaded replies; it never adds a row (D-20)
- `message.updated` case in `handleServerEvent`
- Edit item shown only on the viewer's own confirmed rows (display only, policy stays server-side)
- Composer edit mode: "Editing message" chip with "Cancel edit", Save label, draft set aside and restored on save, cancel, or a reply replacing the edit; refusals shown under the composer with text kept

## Task Commits

1. **Task 1: message.updated patches row and quotes** - `6678296` (test), `0832206` (feat)
2. **Task 2: Edit own messages in the composer** - `0da3f63` (test), `b1f6750` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `frontend/src/chats/messages.ts` - `patchMessage`
- `frontend/src/ws/events.ts` - `message.updated` case
- `frontend/src/components/MessageActionsMenu.tsx` - optional Edit item
- `frontend/src/components/MessageRow.tsx`, `MessageList.tsx` - `onEdit` threaded, own rows only
- `frontend/src/components/Composer.tsx` - edit variant of `ComposerTarget`, `onSave`, draft set-aside, inline save error
- `frontend/src/pages/ChatPage.tsx` - `save` via `client.PATCH`, edit target
- tests: `events.test.ts`, `Composer.test.tsx`, `ChatPage.test.tsx`

## Decisions Made
- `schema.d.ts` already current; nothing to commit for the regeneration step
- Composer derives set-aside/restore from target transitions during render, matching the ChatPage chat-switch pattern

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. Full frontend suite (178 tests), lint and build pass; built bundle holds "Editing message", "Cancel edit" and "Save".

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Next Phase Readiness
Edit half of SC2 is in place in the UI; the two-window human check (D4) is left for end-of-phase verification.

## Self-Check: PASSED
