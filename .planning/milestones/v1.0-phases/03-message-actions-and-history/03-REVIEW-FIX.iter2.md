---
phase: 03-message-actions-and-history
fixed_at: 2026-11-28T03:21:45.752Z
review_path: /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/03-message-actions-and-history/03-REVIEW.md
iteration: 1
findings_in_scope: 4
fixed: 4
skipped: 0
status: all_fixed
---

# Phase 3: Code Review Fix Report

**Fixed at:** 2026-11-28T03:21:45.752Z
**Source review:** /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/03-message-actions-and-history/03-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 4
- Fixed: 4
- Skipped: 0

Info findings IN-01 to IN-05 are out of scope (fix_scope critical_warning) and remain in REVIEW.md.

Verification ran in an isolated worktree (`.claude/worktrees/rf-03-...`, removed afterwards) with the main checkout's `frontend/node_modules` linked in. Backend: ruff check, ruff format --check, mypy app, full pytest (312 passed). Frontend: full vitest (213 passed), biome lint, vite build. Each new test was shown to fail with its fix reverted. The commits were fast-forwarded onto `gsd/phase-01-runnable-stack-and-accounts`.

## Fixed Issues

### WR-01: Typing throttle map grows without bound and is written before authorization

**Files modified:** `backend/app/realtime/ws.py`, `backend/tests/test_realtime/test_typing.py`
**Commit:** d5208d8
**Applied fix:** Fixed by the orchestrator's ruled alternative, not the REVIEW.md fix: the throttle stays on `hub.typing_relayed` per user and chat (D-26) and `policy.can_post` stays the access check. A typing frame whose `chat:{chat_id}` topic is not in `connection.topics` is now dropped before the throttle lookup, the throttle write and the database session. This bounds the map to chats the user is subscribed to and removes the per-frame query for foreign chat ids. The existing foreign-chat test now asserts `hub.typing_relayed` has no key for that chat.
**Follow-up test:** 577e1b3 adds `test_typing_is_dropped_when_the_sender_is_subscribed_but_cannot_post` (bob subscribed at the hub to a chat he is not a member of); it fails when the `policy.can_post` call is removed from the relay.
**Status:** fixed: requires human verification (authorization and logic path)

### WR-02: Overlapping re-reads clobber the shared `rereadUpdates` buffer and lose edits

**Files modified:** `frontend/src/chats/messages.ts`, `frontend/src/chats/messages.test.ts`
**Commit:** 734eb5c
**Applied fix:** The `finally` of `rereadMessages` deletes the chat's `rereadUpdates` entry only when it is still this call's own `updates` array. No in-flight map; the second re-read still runs. New test: two overlapping re-reads of one chat, an edit arriving after the first finishes still wins over the stale second page.
**Status:** fixed: requires human verification (logic)

### WR-03: A dropped typing event closes the client's socket

**Files modified:** `backend/app/realtime/hub.py`, `backend/app/realtime/ws.py`, `backend/tests/test_realtime/test_hub.py`
**Commit:** 2789c78
**Applied fix:** `Hub.publish` gained a keyword-only `droppable: bool = False`. On `asyncio.QueueFull` a droppable frame is skipped and any other frame still closes the connection with 1013. The typing relay passes `droppable=True`. New hub test: a full queue plus a droppable typing event leaves the connection open and the queue unchanged. The existing full-queue test covers the non-droppable close.
**Status:** fixed: requires human verification (logic)

### WR-04: Edit save resolves against a stale target and can cancel the user's newer reply/edit

**Files modified:** `frontend/src/pages/ChatPage.tsx`, `frontend/src/pages/ChatPage.test.tsx`
**Commit:** 356f226
**Applied fix:** Fixed by the orchestrator's ruled partial alternative, not the full REVIEW.md fix: only the stale clear. `save` now does `setTarget((current) => (current === target ? null : current))`. No `saving` flag (a second PATCH with the same text is a server-side no-op, D-36) and no composer-target clear on delete (D-11 fixes that behaviour). New test: a reply started during an in-flight save survives it.
**Status:** fixed: requires human verification (logic)

---

_Fixed: 2026-11-28T03:21:45.752Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
