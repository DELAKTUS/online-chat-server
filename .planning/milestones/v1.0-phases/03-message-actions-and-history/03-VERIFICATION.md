---
phase: 03-message-actions-and-history
verified: 2026-11-29T09:45:00Z
status: passed
score: 18/18 must-haves verified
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
  - .planning/phases/03-message-actions-and-history/03-12-PLAN.md
  - .planning/phases/03-message-actions-and-history/03-12-SUMMARY.md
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
  - scripts/history_prepend_frames.mjs
  - scripts/ws_smoke.py
covered_digest: "v4:sha256:006c2477d382681fda3d76579e5fc218935632b11b7e869ae539cbe3d728c714"
behavior_unverified: 0
overrides_applied: 5
overrides:
  - must_have: "When an older page of 50 lands at the top of #long-history (10,500 messages), no painted frame shows the rows on screen moved: a mid-viewport reference row stays within 3 px of where it was when the page request started, on every measured page, for a wheel reader, a script-scrolled reader and a reader on a 4x CPU throttle (D-27, G-03-2)"
    reason: "User accepted the residual on 2026-11-29: after plan 03-12, under host load 9 to 12 about 1 in 80 wheel-scrolled pages still stays shifted 42 px (5 of 429; 0 of 60 script-scrolled), where before the fix every page shifted. A fix that does not depend on react-virtuoso 50 ms scroll-direction window is tracked as ROADMAP backlog 999.1."
    accepted_by: "Razmik Zakharyan"
    accepted_at: "2026-11-29T09:14:00Z"
  - must_have: "No page leaves a lasting shift: the last painted sample, 900 ms after each response, is within 3 px of the start position (D-27, G-03-2)"
    reason: "User accepted the residual on 2026-11-29: after plan 03-12, under host load 9 to 12 about 1 in 80 wheel-scrolled pages still stays shifted 42 px (5 of 429; 0 of 60 script-scrolled), where before the fix every page shifted. A fix that does not depend on react-virtuoso 50 ms scroll-direction window is tracked as ROADMAP backlog 999.1."
    accepted_by: "Razmik Zakharyan"
    accepted_at: "2026-11-29T09:14:00Z"
  - must_have: "Scrolling to the very top still loads pages of 50, renders quotes and ends with 'Beginning of #long-history', with no painted shift on any of the older pages (D-27, D-28, D-30)"
    reason: "User accepted the residual on 2026-11-29: after plan 03-12, under host load 9 to 12 about 1 in 80 wheel-scrolled pages still stays shifted 42 px (5 of 429; 0 of 60 script-scrolled), where before the fix every page shifted. A fix that does not depend on react-virtuoso 50 ms scroll-direction window is tracked as ROADMAP backlog 999.1."
    accepted_by: "Razmik Zakharyan"
    accepted_at: "2026-11-29T09:14:00Z"
  - must_have: "scripts/history_prepend_frames.mjs, run by hand against the compose stack, exits 1 on the unfixed bundle (shifted pages) and 0 on the fixed one, so the repository keeps a check that fails when the shift comes back (K020, D-27)"
    reason: "User accepted the residual on 2026-11-29: after plan 03-12, under host load 9 to 12 about 1 in 80 wheel-scrolled pages still stays shifted 42 px (5 of 429; 0 of 60 script-scrolled), where before the fix every page shifted. A fix that does not depend on react-virtuoso 50 ms scroll-direction window is tracked as ROADMAP backlog 999.1."
    accepted_by: "Razmik Zakharyan"
    accepted_at: "2026-11-29T09:14:00Z"
  - must_have: "In a room seeded with 10,500 messages, scrolling up loads older pages as the reader goes, the view never jumps, replies show their quotes and 'Beginning of #long-history' shows at the top (03-07, SC3)"
    reason: "User accepted the residual on 2026-11-29: after plan 03-12, under host load 9 to 12 about 1 in 80 wheel-scrolled pages still stays shifted 42 px (5 of 429; 0 of 60 script-scrolled), where before the fix every page shifted. A fix that does not depend on react-virtuoso 50 ms scroll-direction window is tracked as ROADMAP backlog 999.1."
    accepted_by: "Razmik Zakharyan"
    accepted_at: "2026-11-29T09:14:00Z"
re_verification:
  previous_status: human_needed
  previous_score: 8/12
  gaps_closed:
    - "Four behavior-unverified scroll truths (follow and pill, 10,500-message scroll, delete above view, reconnect view stability): run as UAT in real Chrome, see 03-UAT.md"
    - "Cross-window reply, edit, typing and delete checks: UAT tests 5 to 8, all pass"
    - "G-03-2 (older page shifts a visible row): plan 03-12, residual accepted by the user"
  gaps_remaining: []
  regressions: []
---

# Phase 3: Message Actions and History Verification Report

**Phase Goal:** Users reply to, edit and delete messages, see who is typing, and read back through long history without the chat jumping
**Verified:** 2026-11-29T09:45:00Z
**Status:** passed
**Re-verification:** Yes, after UAT and gap-closure plan 03-12 (HEAD 1284b1f)

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | SC1: reply shows the original quoted; deleted original shows a "message deleted" note | VERIFIED | `reply_to_seq` column with `ck_messages_reply_to_seq` and viewonly `Message.reply_to` (`models/message.py` 30-51); loaded in one query (`repositories/message.py`); `MessageRow.tsx` renders "replied to X:" / "replied:" and "> snippet" or "> message deleted" (lines 86-90). Backend subset 233 passed; vitest 510 passed; UAT test 5 pass. |
| 2 | SC2: edit own message shows new text with gray "(edited)"; delete own message disappears for everyone | VERIFIED | `MessageService.edit_message/delete_message` (`services/message.py`): row lock, `post_refusal`, `policy.can_edit_message` (author and can_post), publish `message.updated` / `message.deleted` after commit; `MessageRow.tsx` line 59 gray "(edited)". UAT tests 6 and 8 pass. |
| 3 | SC3 mechanics: scrolling up loads older pages; a room of 10,500 messages stays queryable | VERIFIED | `MessageList.tsx` `startReached` -> `fetchMessagePage(before_seq)` -> `mergeIntoCache`, `firstItemIndex` anchor, fixed-height `HistoryRow`. Keyset page plans checked at 10,500 messages in 03-07 and kept by later plan checks. The live 10,500-message room served 429+ pages in the 03-12 runs and 20 more in this run. |
| 4 | SC5: user sees when another participant of the open chat is typing | VERIFIED | `ws.py` 96-114: typing frame, relay throttle (`TYPING_RELAY_INTERVAL_SECONDS`), eligibility check, `TypingStarted` to others; `TypingLine.tsx` text "X is typing…". `test_typing.py`, `TypingLine.test.tsx` pass; UAT test 7 pass. |
| 5 | Reply UI: menu Reply, chip, `reply_to_seq` sent, cancel by x/Esc | VERIFIED | `MessageActionsMenu.tsx`, `Composer.tsx`, `ChatPage.tsx`; vitest pass; UAT test 5 pass. |
| 6 | Edit/delete UI: Edit and Delete in menu, Save mode, draft set aside, deleted seq never returns | VERIFIED | `Composer.tsx`, `ConfirmDialog.tsx`, `messages.ts` `removeMessage`; vitest pass; UAT tests 6 and 8 pass. |
| 7 | Reconnect re-read: held range re-read after resync, edits and deletes show, no pill count | VERIFIED | `socket.ts` onopen -> `resyncMessages` -> `rereadMessages` (key link verified); `messages.test.ts` passes; UAT test 4 pass. |
| 8 | Backend rules: reply_to_seq bounds -> 422, DB check, blank or over-3 KB refused, deleted seq not reused, id bounds | VERIFIED | `services/message.py` send(): rollback and 422 when `reply_to_seq >= seq`; schema bounds; `test_messages.py`, `test_id_bounds.py`, `test_races`, `test_message.py` pass (233 passed). |
| 9 | SC4 / UI-05: chat scrolls on a new message only at the bottom; never moves while reading older messages; pill; own send scrolls | VERIFIED | `MessageList.tsx`: `followOutput`, `atBottomThreshold`, `atBottomStateChange`, `followOwnSend`, pill. UAT test 1 pass in real Chrome with measured values (ref y unchanged, pill (1) (2) (3), pill click gap 0, own send gap 0); 03-12 replay of test 1 passes. |
| 10 | 03-07: in a 10,500-message room scrolling up loads pages, the view never jumps, quotes show, "Beginning of #long-history" at the top | PASSED (override) | Pages load, quotes render and the top row reads "Beginning of #long-history" (UAT test 2, 209 requests). Residual shift accepted, see Overrides. This run: `wheel-burst 20` 0 shifted, `idle-js 5` 0 shifted. |
| 11 | 03-09: delete above a scrolled-up reader does not move the visible rows; at the bottom the list stays | VERIFIED | Restore logic in `MessageList.tsx` (heldItems, restore ref, rAF scrollTop adjust). UAT test 3 pass; 03-12 replay: ref y 433 for every delete, at-bottom gap 0. |
| 12 | 03-11: scrolled-up reader keeps view through a reconnect re-read | VERIFIED | UAT test 4 pass in real Chrome (missed edits and deletes shown, view fixed, no pill). |
| 13 | 03-12 T1: no painted frame shows rows moved on any older page (3 px) for wheel, script-scrolled and 4x throttle readers | PASSED (override) | Prop `skipAnimationFrameInResizeObserver` present (`MessageList.tsx`). Before fix 20 of 20 pages shifted; after it 5 of 429 wheel pages stay shifted 42 px (host load 9 to 12), 0 of 60 script-scrolled. Override accepted. |
| 14 | 03-12 T2: no lasting shift (last sample within 3 px) | PASSED (override) | Same residual, the 5 shifted pages are the lasting ones. Override accepted. |
| 15 | 03-12 T3: scroll to the top loads pages of 50, quotes, "Beginning of #long-history", no shift on any page | PASSED (override) | Top reached with quotes and beginning row; 3 of 209 pages shifted in the UAT-2 replay (before fix 67). Override accepted. |
| 16 | 03-12 T4: follow, pill, own-send scroll and delete-above restore still behave as UAT tests 1 and 3 expect | VERIFIED | UAT tests 1 and 3 pass; 03-12 SUMMARY replays of tests 1 and 3 pass with measured values; vitest 510 passed. |
| 17 | 03-12 T5: `history_prepend_frames.mjs` exits 1 on the unfixed bundle and 0 on the fixed one | PASSED (override) | Exit 1 on the unfixed bundle (20 shifted, 8 lasting) is recorded in 03-12 SUMMARY. Fixed bundle exits 1 on about 1 in 80 wheel pages under load, hence the override. Verifier re-run on the fixed bundle at localhost:8083, load 5: `idle-js 5` exit 0 and `wheel-burst 20` exit 0, both ending `ok   history-prepend-frames`; no arguments exits 2 with usage. |
| 18 | 03-12 T6: only error added is "ResizeObserver loop completed with undelivered notifications.", at most 2 per page | VERIFIED | Verifier runs: `idle-js 5` 7 window errors (all that text), `wheel-burst 20` 22 window errors (all that text); 0 console errors, 0 exceptions in both. |

**Score:** 18/18 truths verified or carried by override (5 PASSED (override), 13 VERIFIED, 0 behavior-unverified).

### Overrides

Truths 10, 13, 14, 15 and 17 are one accepted deviation, written five times in the frontmatter (accepted by Razmik Zakharyan, 2026-11-29): about 1 in 80 wheel-scrolled pages stays shifted 42 px under host load 9 to 12 because react-virtuoso drops its scroll correction after its 50 ms scroll-direction window. Follow-up is ROADMAP backlog 999.1 (Phase 3 deferred UAT follow-up). In this run at load 5 no page shifted (25 measured, 0 shifted); that does not remove the residual.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `frontend/src/components/MessageList.tsx` | Virtuoso with `skipAnimationFrameInResizeObserver`, anchor, pill, restore | VERIFIED | `verify.artifacts` 03-12, 03-09, 03-03 all passed; used by ChatPage |
| `scripts/history_prepend_frames.mjs` | Per-frame Chrome check, contains `Emulation.setCPUThrottlingRate` | VERIFIED | exists, runs, exits 0 and 2 as specified |
| `frontend/src/chats/messages.ts` (+ test) | paging, merge, re-read, removeMessage | VERIFIED | `verify.artifacts` 03-11 and 03-09 passed |
| `frontend/src/components/ConfirmDialog.tsx`, `MessageActionsMenu.tsx`, `TypingLine.tsx`, `Composer.tsx`, `MessageRow.tsx` | UI | VERIFIED | all imported and rendered, no stubs |
| `backend/app/services/message.py`, `policy.py`, `repositories/message.py`, `realtime/ws.py`, `schemas/events.py` | send, edit, delete, typing | VERIFIED | read in full; wired from endpoints and ws |
| `scripts/ws_smoke.py`, `scripts/explain_plans.py` | live checks | PRESENT | exist and cover Phase 3 (reply, edit, typing, delete, plans); not re-run in this verification |

### Key Link Verification

| From | To | Via | Status |
|------|----|-----|--------|
| MessageList.tsx | react-virtuoso index.mjs | `skipAnimationFrameInResizeObserver` prop (present at index.mjs 451, 2572, 2686) | WIRED |
| history_prepend_frames.mjs | MessageRow.tsx | `data-seq` attribute (1 occurrence in MessageRow) | WIRED |
| socket.ts | messages.ts | onopen -> resyncMessages -> rereadMessages | WIRED |
| MessageList.tsx | messages.ts | startReached -> fetchMessagePage -> mergeIntoCache | WIRED |
| events.ts | messages.ts / chatStore.ts | message.deleted -> removeMessage; markDeleted; noteArrival | WIRED |
| RightPanel.tsx | ConfirmDialog.tsx | LeaveRoom renders ConfirmDialog | WIRED |

### Data-Flow Trace (Level 4)

| Artifact | Data | Source | Real data | Status |
|----------|------|--------|-----------|--------|
| MessageRow quote | reply_to.snippet | joined original row, read live | yes | FLOWING |
| MessageRow "(edited)" | edited_at | `func.now()` on edit | yes | FLOWING |
| TypingLine | typing[chatId] | typing.started from ws relay | yes | FLOWING |
| MessageList older rows | cache.items | GET messages before_seq, 10,500-message room | yes | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Frontend suite | `npm --prefix frontend run test -- --run` | 28 files, 510 passed | PASS |
| Phase 3 backend tests | `uv run --project backend pytest` on test_message (service, repo, schema, api), test_typing, test_hub, test_ws, test_policy, test_id_bounds, test_races | 233 passed | PASS |
| Check script on fixed bundle, script-scrolled | `history_prepend_frames.mjs http://localhost:8083/chats/2 ... idle-js 5` | pages 5 measured 5 shifted 0 lasting 0, ok, exit 0 | PASS |
| Check script on fixed bundle, wheel | same, `wheel-burst 20` | pages 20 measured 20 shifted 0 lasting 0, ok, exit 0 | PASS |
| Check script without arguments | `node scripts/history_prepend_frames.mjs` | usage line, exit 2 | PASS |

Reported by the orchestrator and not re-run here: `ruff check`, `mypy app`, `biome` lint and frontend build exit 0; full backend pytest 895 passed, 2 failed, both `test_services/test_auth.py::test_issue_session_*`, Phase 8 plan 08-07 red test between its test and implementation commits, and that file passes at HEAD. No Phase 3 test failed.

### Probe Execution

Step 7c: SKIPPED (no probe-*.sh declared by this phase).

### Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|--------------|-------------|--------|----------|
| MSG-03 | 03-01, 03-05, 03-06, 03-07 | reply with quote or "message deleted" | SATISFIED | truths 1, 5, 8; UAT 5 |
| MSG-04 | 03-04, 03-05, 03-07, 03-08, 03-11 | edit own message, gray "edited" | SATISFIED | truths 2, 6; UAT 6 |
| MSG-05 | 03-04, 03-07, 03-09, 03-11 | delete own message | SATISFIED | truths 2, 6, 7, 11; UAT 3, 8 |
| MSG-07 | 03-03, 03-07, 03-12 | history loads on scroll, 10,000+ usable | SATISFIED | truths 3, 10, 13 to 15 (residual accepted) |
| MSG-11 | 03-02, 03-07, 03-10 | typing shown to other participants | SATISFIED | truth 4; UAT 7 |
| UI-05 | 03-03, 03-09, 03-11, 03-12 | scroll only at bottom, never moves while reading older | SATISFIED | truths 9, 11, 12, 16; UAT 1, 3, 4 |

All six IDs appear in plan frontmatter and in REQUIREMENTS.md (checked, Complete); REQUIREMENTS.md maps no other ID to Phase 3, so no orphans.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| 31 implementation files scanned | - | no TBD/FIXME/XXX/TODO/HACK | none | clean |
| `scripts/history_prepend_frames.mjs` | - | credentials in argv, hand-run only, unstated seed precondition (REVIEW IN-02, IN-03, open) | Info | no goal impact; the check is a manual regression tool |
| `backend/app/services/message.py` | edit_message | publish order of two concurrent edits not tied to commit order (REVIEW IN-01, open) | Info | brief stale text in a tab until the next event or reconnect re-read |

Review ledger (03-REVIEW-DISPOSITION.md): 10 findings, 7 fixed, 3 info open. Security (03-SECURITY.md): 30 of 30 threats closed.

### Human Verification Required

None open. The earlier human items (four scroll checks and four cross-window checks) were run as UAT (03-UAT.md, 8 tests, 7 pass, test 2 resolved by 03-12 with the accepted residual).

### Gaps Summary

No gaps. The phase goal holds in the current code: reply, edit, delete, typing and history paging work and are tested at backend, frontend and real-browser level. The one known limit is the accepted residual stale row shift on about 1 in 80 wheel-scrolled older pages under heavy host load (override, backlog 999.1). Not re-run in this verification: `ws_smoke.py`, `explain_plans.py` (the latter is now a Phase 3 to 8 harness seeding thousands of rows), and the lint, type and build gates.

---

_Verified: 2026-11-29T09:45:00Z_
_Verifier: Claude (gsd-verifier)_
