---
phase: 03-message-actions-and-history
verified: 2026-11-28T04:00:00Z
status: human_needed
score: 8/12 must-haves verified
covered_files:
  - .planning/phases/03-message-actions-and-history/03-01-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-01-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-02-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-02-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-03-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-03-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-04-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-04-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-05-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-05-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-06-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-06-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-07-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-07-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-08-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-08-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-09-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-09-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-10-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-10-SUMMARY.md
  - .planning/phases/03-message-actions-and-history/03-11-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-11-SUMMARY.md
  - backend/app/api/dependencies.py
  - backend/app/api/v1/endpoints/chats.py
  - backend/app/api/v1/endpoints/messages.py
  - backend/app/api/v1/endpoints/rooms.py
  - backend/app/api/v1/endpoints/sessions.py
  - backend/app/core/config.py
  - backend/app/main.py
  - backend/app/models/message.py
  - backend/app/policy.py
  - backend/app/realtime/hub.py
  - backend/app/realtime/ws.py
  - backend/app/repositories/message.py
  - backend/app/schemas/events.py
  - backend/app/schemas/message.py
  - backend/app/services/message.py
  - frontend/src/chats/messages.ts
  - frontend/src/components/Composer.tsx
  - frontend/src/components/ConfirmDialog.tsx
  - frontend/src/components/MessageActionsMenu.tsx
  - frontend/src/components/MessageList.tsx
  - frontend/src/components/MessageRow.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/components/TypingLine.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/state/chatStore.ts
  - frontend/src/ws/events.ts
  - frontend/src/ws/socket.ts
  - scripts/explain_plans.py
  - scripts/ws_smoke.py
covered_digest: "v4:sha256:e9aeeb589b1d0349f07bce260e7f1ad584a23bd646b04280a4a1a37318bbd46d"
behavior_unverified: 4
overrides_applied: 0
behavior_unverified_items:
  - truth: "While the reader is scrolled up the view does not move when messages arrive; at the bottom it follows; own send scrolls; the New messages pill floats over the list, jumps to the bottom, hides and resets (03-03, UI-05, SC4)"
    test: "Open a room in two browser windows. In window A scroll up a few screens, send messages from window B, watch A. Scroll A to the bottom, send from B again. Send from A while scrolled up."
    expected: "A does not move while scrolled up and the pill reads 'New messages (N) ↓'; at the bottom A follows each new message; a send from A scrolls A to the bottom; clicking the pill jumps to the bottom and hides it; the list height never changes when the pill shows."
    why_human: "jsdom has no layout; react-virtuoso follow/at-bottom behaviour needs a real browser. Code is present and wired (followOutput, atBottomStateChange, pill) but no test exercises the scroll invariant."
  - truth: "In a room seeded with 10,500 messages, scrolling up loads older pages as the reader goes, the view never jumps, replies show their quotes and 'Beginning of #long-history' shows at the top (03-07, SC3)"
    test: "Seed a room named long-history with 10,500 messages (SQL seed in 03-07 Task 2), open it, scroll up continuously to the very top."
    expected: "Pages of 50 load as the top is approached, no visible jump or flicker, quotes render, the top row ends with 'Beginning of #long-history'."
    why_human: "Perceived smoothness on real data and real layout; paging calls are tested only against jsdom doubles."
  - truth: "While the reader is scrolled up, a message deleted above the visible rows (for example from another tab) does not move the visible rows; at the bottom the list stays at the bottom (03-09, D-31, SC4)"
    test: "Window A scrolled up in a room with many messages; delete a message that sits above A's visible rows from window B (own message)."
    expected: "A's visible rows stay at the same screen position; at the bottom A stays at the bottom."
    why_human: "The anchor restore in MessageList.tsx (getBoundingClientRect plus requestAnimationFrame) needs real layout; jsdom returns zeros."
  - truth: "A reader scrolled up in the open chat keeps their view through a reconnect whose re-read changes or removes rows above it (03-11, D-08, D-31)"
    test: "With window A scrolled up, stop the backend container (or drop the network), edit and delete messages above A's view from window B after restoring B's access, then bring the backend back and let A reconnect."
    expected: "A shows the missed edits and deletes, its view does not move and no New messages pill appears."
    why_human: "Needs a real socket disconnect and real layout; rereadMessages data logic is unit tested, the scroll invariant is not."
human_verification:
  - test: "Reply flow in two windows: choose Reply on a message in A, send; delete the original in B."
    expected: "Window B sees 'replied to <name>:' with the quoted snippet; after the original is deleted both windows show '> message deleted'. Chip 'Replying to: <name>' clears on send, on x and on Esc."
    why_human: "Visual layout of the quote block and chip, cross-window behaviour."
  - test: "Edit flow in two windows (03-08 Task 2): Edit an own message in A, save."
    expected: "Both windows show the new text with a gray '(edited)'; the draft typed before Edit comes back in A; Esc cancels and restores the draft."
    why_human: "Cross-window behaviour on the live stack, gray styling."
  - test: "Typing line (03-10 Task 2): type in window A, watch window B and A."
    expected: "B shows 'alice is typing…' in a gray fixed-height line under the list within about a second, A shows none for itself, the name clears 6 s after the last keystroke and at once when A's message arrives."
    why_human: "Timing across real sockets and real keyboard input."
  - test: "Delete flow: Delete on an own message opens 'Delete message?' with Cancel focused."
    expected: "Confirm removes the row in every window; Cancel leaves it; menu shows Delete only on own messages."
    why_human: "Radix dropdown and alert-dialog focus handling in a real browser."
---

# Phase 3: Message Actions and History Verification Report

**Phase Goal:** Users reply to, edit and delete messages, see who is typing, and read back through long history without the chat jumping
**Verified:** 2026-11-28T04:00:00Z
**Status:** human_needed
**Re-verification:** No, initial verification (code at HEAD 8b0487f, after the review fixes)

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | SC1: reply shows the original quoted; deleted original shows a "message deleted" note | VERIFIED | `reply_to_seq` column + `ck_messages_reply_to_seq` (migration 0006, model), viewonly `Message.reply_to` joined in one loader set (`repositories/message.py` LOADERS), quote read live so edits show and deletes give null; `MessageRow.tsx` renders "replied to X:" / "replied:" + "> snippet" / "> message deleted". Backend tests (reply, null quote after delete, one-SELECT page) and ChatPage vitest pass; live smoke through nginx: reply carried snippet, after delete history kept reply_to_seq with reply_to null. |
| 2 | SC2: edit own message shows new text with gray "(edited)"; delete own message disappears for everyone | VERIFIED | `PATCH/DELETE /chats/{id}/messages/{seq}` in `endpoints/messages.py`; `MessageService.edit_message/delete_message` lock the row (`with_for_update`), ask `policy.can_edit_message/can_delete_message` (author only), publish `message.updated`/`message.deleted` after commit. Frontend: `patchMessage`/`removeMessage`, `MessageRow` gray "(edited)", ConfirmDialog. Live smoke: edit reached other socket in 6 ms with edited_at, delete reached with {chat_id, seq, author_id}. 403/404/422/race tests pass. |
| 3 | SC3 mechanics: scrolling up loads older pages (one in flight, fixed-height top row), a 10,000+ message room stays queryable | VERIFIED | `MessageList.tsx` `startReached` -> `fetchMessagePage(before_seq)` -> `mergeIntoCache`, `firstItemIndex` prepend anchor, `HistoryRow` h-8 in three states, old load button removed. `scripts/explain_plans.py` run live against the rebuilt stack on 10,500 messages: newest page, before_seq, after_seq, single-message loader and row-lock plans use index scans, no Seq Scan on messages, Batches 1; the script rolls back. |
| 4 | SC5: user sees when another participant of the open chat is typing | VERIFIED | `ws.py` parses `ClientMessage`, checks subscription, 2 s throttle before the DB, `policy.can_post`, publishes `typing.started` excluding the sender; `Composer` sends at most one frame per 3 s when not editing; `TypingLine` fixed height, 6 s expiry, clears on the author's message. Backend typing tests, TypingLine/chatStore/socket vitest pass; live smoke: other tab of the same user received typing.started with the right username. |
| 5 | Reply UI: menu Reply, chip with name, reply_to_seq sent, cancel by x/Esc, cleared on chat switch, failed reply retried with same body | VERIFIED | `MessageActionsMenu.tsx`, `Composer.tsx` (ComposerTarget, "Cancel reply"), `ChatPage.tsx` send() posts `reply_to_seq`; ChatPage/Composer vitest (lines 650-780) pass. |
| 6 | Edit/delete UI: Edit only on own messages, Save mode, draft set aside, server refusal keeps text, deleted seq never returns | VERIFIED | `Composer.tsx` edit mode, `save()` in ChatPage, `messages.ts` `removeMessage`+`markDeleted`, `mergeIntoCache`/`patchMessage` skip deleted seqs; ChatPage/events vitest pass (full vitest 217/217). WR-04 fix (stale target) present in `save()`. |
| 7 | Reconnect re-read: held range re-read page by page, edits and deletes during the outage show, non-open chat caches dropped, no pill count | VERIFIED | `socket.ts` onopen -> `resyncMessages` then `rereadMessages`; `messages.ts` buffers edits, honours deleted seqs, one request at a time; `mergeIntoCache` not `noteArrival`; 7 tests in `messages.test.ts` pass. |
| 8 | Backend rules: reply_to_seq 0 -> 422, beyond last_seq -> 422 with no side effect, DB check refuses bad values, blank/over-3 KB refused, deleted seq not reused, ids/skip bounded | VERIFIED | Backend pytest 329 passed; schema `ge=1, le=MAX_SEQ`; send() rolls back before the insert when `reply_to_seq >= seq`; WR-01/WR-02 fixes present (`skip` le=2147483647, edit re-read 404). |
| 9 | SC4 / UI-05: chat scrolls on a new message only at the bottom; never moves while reading older messages; pill; own send scrolls | PRESENT_BEHAVIOR_UNVERIFIED | Code present and wired (`followOutput`, `atBottomThreshold` 32, `atBottomStateChange`, `followOwnSend`, pill, `arrivals`) but no test can exercise scroll in jsdom. See human verification. |
| 10 | 10,500-message room scrolls to the start without jumps (03-07 backstop truth) | PRESENT_BEHAVIOR_UNVERIFIED | Backend plans verified; the real-browser scroll was never run. |
| 11 | Delete above a scrolled-up reader does not move the visible rows (03-09 backstop truth) | PRESENT_BEHAVIOR_UNVERIFIED | Anchor restore present in `MessageList.tsx` (measure, requestAnimationFrame, scrollTop adjust); needs real layout. |
| 12 | Scrolled-up reader keeps their view through a reconnect re-read (03-11 backstop truth) | PRESENT_BEHAVIOR_UNVERIFIED | Data logic verified; view stability needs a real browser and a real disconnect. |

**Score:** 8/12 truths verified (4 present, behavior-unverified)

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/migrations/versions/0006_add_messages_reply_to_seq.py` | column + check | VERIFIED | one-line docstring, no FK, named constraint |
| `backend/app/repositories/message.py` | LOADERS, get_loaded, get_for_update | VERIFIED | wired in service; one SELECT per page (test + EXPLAIN) |
| `backend/app/services/message.py` | send/edit/delete, publish after commit | VERIFIED | wired from endpoints |
| `backend/app/policy.py` | can_edit_message, can_delete_message | VERIFIED | author and membership |
| `backend/app/realtime/ws.py`, `hub.py`, `schemas/events.py` | typing relay, exclude_user_id, ClientMessage | VERIFIED | live smoke and tests |
| `frontend/src/api/schema.d.ts` | regenerated types | VERIFIED | contains reply_to_seq, MessageQuote, ClientMessage, TypingStarted, patch/delete ops; tsc passes |
| `MessageList.tsx`, `MessageRow.tsx`, `MessageActionsMenu.tsx`, `Composer.tsx`, `ConfirmDialog.tsx`, `TypingLine.tsx`, `messages.ts`, `chatStore.ts`, `events.ts`, `socket.ts` | UI and state | VERIFIED | all imported and used from ChatPage / socket start; no stubs |
| `scripts/ws_smoke.py`, `scripts/explain_plans.py` | live checks | VERIFIED | re-run by the verifier, both pass |

### Key Link Verification

| From | To | Via | Status |
|------|----|-----|--------|
| services/message.py | repositories/message.py | get_loaded before publishing message.created/updated | WIRED |
| repositories/message.py | models/message.py | joinedload(Message.reply_to).joinedload(Message.author) | WIRED |
| ws.py | policy.py / hub.py | can_post, hub.publish(exclude_user_id) | WIRED |
| main.py | schemas/events.py | ClientMessage in OpenAPI | WIRED |
| ws/events.ts | chats/messages.ts / chatStore.ts | patchMessage, removeMessage, noteArrival, noteTyping, clearTyping | WIRED |
| MessageList.tsx | chats/messages.ts | startReached -> fetchMessagePage -> mergeIntoCache | WIRED |
| ChatPage.tsx | REST | POST with reply_to_seq, PATCH, DELETE | WIRED |
| Composer.tsx | socket.ts | onTyping -> sendTyping | WIRED |
| socket.ts | messages.ts | onopen -> resyncMessages.then(rereadMessages) | WIRED |
| RightPanel.tsx | ConfirmDialog.tsx | LeaveRoom renders ConfirmDialog | WIRED |

### Data-Flow Trace (Level 4)

| Artifact | Data | Source | Real data | Status |
|----------|------|--------|-----------|--------|
| MessageRow quote | reply_to.snippet | live joinedload of the original row | yes | FLOWING |
| MessageRow "(edited)" | edited_at | DB `func.now()` on edit | yes | FLOWING |
| TypingLine | typing[chatId] | typing.started from ws relay | yes | FLOWING |
| MessageList older rows | cache.items | GET messages before_seq | yes | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Backend suite | `uv run pytest -q` | 329 passed | PASS |
| ruff / mypy | `uv run ruff check .`, `uv run mypy app` | clean | PASS |
| Frontend suite | `npx vitest run` | 18 files, 217 passed | PASS |
| Lint / types | `npx biome lint .`, `npx tsc --noEmit` | clean | PASS |
| Live smoke through nginx (stack rebuilt from HEAD) | `scripts/ws_smoke.py` in backend container | WS SMOKE OK (reply, edit 6 ms, typing, delete, history, origin refused) | PASS |
| K029 plans on 10,500 messages | `scripts/explain_plans.py` | EXPLAIN OK, no Seq Scan on messages | PASS |

The smoke script leaves its users and room behind; the verifier deleted the user, room and messages it created (ids 25030, 25031, chat 10010). Rows from earlier runs by others were left alone.

### Probe Execution

Step 7c: SKIPPED (no probe-*.sh declared by this phase).

### Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|--------------|-------------|--------|----------|
| MSG-03 | 03-01, 03-05, 03-06, 03-07 | reply with quote or "message deleted" | SATISFIED | truths 1, 5, 8 |
| MSG-04 | 03-04, 03-05, 03-07, 03-08, 03-11 | edit own message, gray "edited" | SATISFIED | truths 2, 6 (cross-window human check pending) |
| MSG-05 | 03-04, 03-07, 03-09, 03-11 | delete own message | SATISFIED | truths 2, 6, 7 |
| MSG-07 | 03-03, 03-07 | history loads on scroll, 10,000+ usable | SATISFIED (feel needs human) | truth 3; truth 10 pending |
| MSG-11 | 03-02, 03-07, 03-10 | typing shown to other participants | SATISFIED | truth 4 |
| UI-05 | 03-03, 03-09, 03-11 | scroll only at bottom, never moves while reading older | NEEDS HUMAN | truths 9, 11, 12 |

All six IDs appear in plan frontmatter and in REQUIREMENTS.md; REQUIREMENTS.md maps no other ID to Phase 3, so no orphans.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| (29 implementation files scanned) | - | no TBD/FIXME/XXX/TODO/HACK | none | clean |
| backend/app/realtime/hub.py | 52 | `typing_relayed` map is never pruned (one float per user and chat pair) | Info | bounded by users x chats; no goal impact |
| backend/app/services/message.py | edit_message | publish order of two concurrent edits not tied to commit order (REVIEW IN-01, open) | Info | brief stale text in a tab until next event or reconnect re-read |

### Human Verification Required

See `human_verification` and `behavior_unverified_items` in the frontmatter: four real-browser scroll checks (UI-05, SC3, delete above reader, reconnect view stability) plus cross-window checks of reply, edit, typing and delete. None of them has been run (03-VALIDATION.md "Manual-Only Verifications").

### Gaps Summary

No gaps. Every backend behavior is proven by tests and by a live run through nginx against an image rebuilt from HEAD. The frontend logic is proven in jsdom. What remains is the layout-dependent scroll behavior (SC4, "never jumps"), which no test in this repo can exercise; it routes to human verification and holds the status at `human_needed`. Open review item IN-01 is info-level and deliberately left open.

---

_Verified: 2026-11-28T04:00:00Z_
_Verifier: Claude (gsd-verifier)_
