---
phase: 03-message-actions-and-history
plan: 09
subsystem: ui
tags: [react, websocket, tanstack-query, zustand, radix, react-virtuoso]
requires:
  - phase: 03-message-actions-and-history
    provides: DELETE message route and message.deleted event (plan 04), MessageActionsMenu with Edit and patchMessage (plan 08)
provides:
  - removeMessage cache writer and the per-chat deleted-seq record that filters every merge and patch
  - message.deleted event case
  - shared ConfirmDialog used by leave-room and delete
  - Delete item on the viewer's own rows with a page-level confirmation
  - scroll anchor restore around row removals while the reader is scrolled up
affects: [03-10, 03-11]
actuals:
  tokens: 7327
  tasks: 3
  commits: 5
plan_head_before: 074c16d63323e6f5a2ac6c8eb256bfd4d4a9d852
plan_head_after: 67fb81f673a631d620a3a096fd7475be53735ca6
tech-stack:
  added: []
  patterns: [deleted-seq record in the chat store outlives the query cache, one page-level confirm dialog instead of one per row, render-phase anchor capture with rAF restore]
key-files:
  created:
    - frontend/src/components/ConfirmDialog.tsx
  modified:
    - frontend/src/chats/messages.ts
    - frontend/src/state/chatStore.ts
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/components/RightPanel.tsx
    - frontend/src/components/MessageActionsMenu.tsx
    - frontend/src/components/MessageRow.tsx
    - frontend/src/components/MessageList.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx
key-decisions:
  - "Deleted seqs live in the chat store (deleted: Record<chatId, seq[]>), not the query cache, so a late page or a first load racing a delete still finds them"
  - "mergeIntoCache clears pending rows from the unfiltered items, so a late POST answer for a deleted own message does not leave a stuck pending row"
  - "MessageActionsMenu renders Reply, Edit and Delete from one array instead of three copies of the item markup"
  - "The anchor-restore effect runs on every commit with no dependency list: it returns at once when nothing was captured, and avoids a lint suppression"
requirements-completed: [MSG-05, UI-05]
duration: 4 min
completed: 2026-11-28
status: complete
---

# Phase 03 Plan 09: Delete Own Messages Summary

**message.deleted removes the row in every tab and nulls quotes of it, a store-held deleted-seq record keeps it from returning, Delete goes through a ConfirmDialog shared with leave-room, and a scrolled-up reader's view is restored after removals above it**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T02:57:54Z
- **Completed:** 2026-11-28T03:01:10Z
- **Tasks:** 3
- **Files modified:** 11

## Accomplishments
- `removeMessage` drops the row and sets `reply_to` to null on loaded replies (`reply_to_seq` kept, so the chip target and "> message deleted" both work); `mergeIntoCache` and `patchMessage` skip recorded seqs, per chat.
- `ConfirmDialog` (Radix AlertDialog, Cancel first focused, error inside the open dialog) serves leave-room unchanged and the new "Delete message?" dialog.
- Delete item after Edit on own rows only; one dialog in ChatPage sends `DELETE /api/v1/chats/{chat_id}/messages/{seq}`, shows the server's text on failure, removes the row on 204.
- `MessageRow` carries `data-seq`; `MessageList` captures a row a third into the viewport when rows disappear while not at the bottom and corrects `scrollTop` in a `requestAnimationFrame` after commit.

## Task Commits

1. **Task 1: message.deleted removes the row everywhere and the seq never returns** - `fbaccee` (test), `c1adee4` (feat)
2. **Task 2: Delete from the menu through the shared confirmation dialog** - `613fcb9` (test), `94a7278` (feat)
3. **Task 3: A removal above the viewport does not move the reader's view** - `67fb81f` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `frontend/src/components/ConfirmDialog.tsx` - shared controlled AlertDialog
- `frontend/src/chats/messages.ts` - removeMessage, deleted-seq filtering in mergeIntoCache and patchMessage
- `frontend/src/state/chatStore.ts` - deleted record and markDeleted
- `frontend/src/ws/events.ts` - message.deleted case
- `frontend/src/components/RightPanel.tsx` - LeaveRoom renders ConfirmDialog
- `frontend/src/components/MessageActionsMenu.tsx`, `MessageRow.tsx`, `MessageList.tsx`, `frontend/src/pages/ChatPage.tsx` - Delete wiring, data-seq, anchor restore
- `frontend/src/ws/events.test.ts`, `frontend/src/pages/ChatPage.test.tsx` - new behaviours; existing own-row menu test now expects Reply, Edit, Delete

## Decisions Made
See key-decisions. The Phase 6 hook is unchanged: ChatPage decides who gets `onDelete` (display only; `app/policy.py` answers 403).

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## Known Stubs
None.

## Human Check Not Run
Task 3's `<human-check>` (two windows on the compose stack, 60+ messages, delete a message about two screens above a scrolled-up reader, repeat at the bottom) was not run: jsdom has no layout (Pitfall 12) and no compose stack was started in this session. The anchor-restore logic is covered only by the build, lint and the unchanged suite. Recorded in `.planning/WINDOWS.md` as unrun-verify.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- `removeMessage` and the anchor-restore path are ready for plan 11's reconnect re-read, which the plan states reuses them.
- The human scroll check should run before the phase is verified.

## Self-Check: PASSED
- `ConfirmDialog.tsx` exists; commits `fbaccee`, `c1adee4`, `613fcb9`, `94a7278`, `67fb81f` are ancestors of HEAD.
- `npm --prefix frontend test` (188 passed), `run lint` and `run build` exit 0; built bundle holds "Delete message?", "Delete", "Cancel".

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*
