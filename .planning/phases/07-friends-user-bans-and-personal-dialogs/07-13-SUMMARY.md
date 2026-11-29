---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 13
subsystem: ui
tags: [react, dialogs, presence, read-only, vitest]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: can_post and partner on chat-list dialog rows, friendship events that flip can_post in the cache (plan 11)
provides:
  - Dialog header with the partner's presence marker, read-only and deleted-partner forms
  - Dialog right panel with Members (2) and no room controls
  - Read-only notice in place of the composer, live freeze of draft, edit target, pending upload and message menus
  - PendingMessage.error shown after Not sent so a refused send shows the server text
affects: [07-14, 07-15, dialogs]

actuals:
  tokens: 6300
  tasks: 2
  commits: 3
plan_head_before: 75c9bf39bf1e57565c3e14c80f0d58751281fcb2
plan_head_after: 833f0ce0b16a573e9f01799c5c0de351eabbb548

tech-stack:
  added: []
  patterns:
    - "readOnly derived from the chat-list row (kind dm and not can_post); the freeze resets target and deleting during render like the chat-change reset"
    - "MessageList callbacks optional, omitted by spread when readOnly so MessageRow renders no actions button"

key-files:
  created: []
  modified:
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/components/RightPanel.tsx
    - frontend/src/components/MessageList.tsx
    - frontend/src/components/MessageRow.tsx
    - frontend/src/state/chatStore.ts
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/components/RightPanel.test.tsx

key-decisions:
  - "Failed-send text is the server detail shown in its own span after Not sent on the same row"
  - "A pending upload is discarded by an effect when the dialog turns read-only, as part of the unsent draft"
  - "An open delete confirmation is closed by the freeze together with the edit or reply target"
  - "Partner presence selector reads one user id from the presence store so other users' changes do not re-render ChatPage"

requirements-completed: [MSG-02, FRND-07, FRND-09, PRES-01]

coverage:
  - id: D1
    description: "Dialog header shows the partner with marker and suffix while friends, @bob (read-only) when read-only, deleted user (read-only) for a deleted partner, no description"
    requirement: MSG-02
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage dialog"
        status: pass
    human_judgment: false
  - id: D2
    description: "Dialog right panel shows Members (2) with presence on the partner only while friends and a deleted user row for a null partner, no room controls"
    requirement: MSG-02
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#RightPanel dialog"
        status: pass
    human_judgment: false
  - id: D3
    description: "Read-only dialog shows one notice instead of the composer and no row action buttons; turning read-only live discards draft, edit and pending upload and keeps an in-flight send as Not sent with the server text"
    requirement: FRND-07
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage dialog"
        status: pass
    human_judgment: false
  - id: D4
    description: "Friends dialog keeps reply, own edit and delete, and offers no delete on the partner's message"
    requirement: MSG-02
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage dialog offers Reply on every row and Edit and Delete only on the viewer's own"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-29
status: complete
---

# Phase 07 Plan 13: Dialog screen Summary

**Dialog screen with partner presence in the header, a two-member right panel and a read-only notice that freezes the open dialog live, with the server's refusal text on failed sends**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-29T00:46:57Z
- **Completed:** 2026-11-29T00:53:00Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- Dialog header: marker and suffix while friends, plain read-only forms otherwise, no description line.
- Dialog panel: Members (2) from the members endpoint, partner marker only while friends, client-added deleted user row, no room controls.
- Read-only dialog: notice replaces composer, attachment, emoji and reply chip; no actions button, no drop overlay.
- Live freeze: draft, edit or reply target, open delete confirmation and pending upload end at once; an in-flight send ends as Not sent with the server text.

## Task Commits

1. **Failing tests for both tasks** - `4b2da33` (test)
2. **Task 1: Dialog header and the dialog variant of the right panel** - `ea9d07f` (feat)
3. **Task 2: The read-only notice and the live freeze** - `833f0ce` (feat)

**Plan metadata:** recorded in the docs commit that follows this summary.

## Files Created/Modified
- `frontend/src/pages/ChatPage.tsx` - dialog header, readOnly freeze, notice, refusal text on failed sends
- `frontend/src/components/RightPanel.tsx` - dialog branch with Members (2)
- `frontend/src/components/MessageList.tsx` - onReply, onEdit, onDelete optional
- `frontend/src/components/MessageRow.tsx` - error text after Not sent
- `frontend/src/state/chatStore.ts` - PendingMessage.error and setPendingStatus error argument
- `frontend/src/pages/ChatPage.test.tsx`, `frontend/src/components/RightPanel.test.tsx` - dialog tests; test helper answers attachment DELETE and RightPanel mock accepts a chat row

## Decisions Made
See key-decisions in the frontmatter. The freeze leaves chat-store pending rows alone, so `post()` in `ChatPage` still marks the row failed after the composer unmounts.

## Deviations from Plan

### Auto-fixed Issues

**1. [Process] One RED commit for both tasks**
- **Found during:** Task 1
- **Issue:** Both tasks' tests share one describe in `ChatPage.test.tsx`, so a per-task RED commit would split hunks inside one block.
- **Fix:** One `test(07-13)` commit, then one `feat(07-13)` commit per task.
- **Commit:** 4b2da33

**2. [Rule 2 - Missing critical] Close the open delete confirmation on freeze**
- **Found during:** Task 2
- **Issue:** A delete confirmation open at the freeze would stay over a dialog that refuses deletes.
- **Fix:** The freeze check clears `deleting` together with `target`.
- **Files modified:** frontend/src/pages/ChatPage.tsx
- **Commit:** 833f0ce

---

**Total deviations:** 2 (1 process, 1 Rule 2)
**Impact on plan:** No scope change.

## K020 proofs
- Removing the discard effect fails "discards a pending upload when the dialog turns read-only".
- Removing the freeze reset fails "turns read-only in place".

## Issues Encountered
None

## Known Stubs
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Dialog screen complete for 07-14 and 07-15. The Retry button on a refused row stays and resends; the server refuses it again with the same text.

## Self-Check: PASSED

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
