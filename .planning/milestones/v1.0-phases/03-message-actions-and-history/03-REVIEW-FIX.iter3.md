---
phase: 03-message-actions-and-history
fixed_at: 2026-11-28T03:35:00Z
review_path: .planning/phases/03-message-actions-and-history/03-REVIEW.md
iteration: 2
findings_in_scope: 2
fixed: 2
skipped: 0
status: all_fixed
---

# Phase 3: Code Review Fix Report

**Fixed at:** 2026-11-28T03:35:00Z
**Source review:** .planning/phases/03-message-actions-and-history/03-REVIEW.md
**Iteration:** 2

**Summary:**
- Findings in scope: 2
- Fixed: 2
- Skipped: 0

## Fixed Issues

### WR-01: Out-of-range `seq`, `before_seq` and `after_seq` return 500

**Files modified:** `backend/app/api/dependencies.py`, `backend/app/api/v1/endpoints/messages.py`, `backend/app/api/v1/endpoints/rooms.py`, `backend/app/api/v1/endpoints/chats.py`, `backend/app/api/v1/endpoints/sessions.py`, `backend/app/schemas/message.py`, `backend/tests/test_api/test_id_bounds.py`
**Commit:** 5fcc9fa
**Applied fix:** Fixed across all four endpoint files (messages.py, rooms.py, chats.py, sessions.py). `RowId` (`Path(ge=1, le=2147483647)`, INTEGER columns) and `Seq` (`Path(ge=1, le=MAX_SEQ)`, BIGINT) are defined once beside `current_user` in `dependencies.py` and used for every `chat_id`, `session_id` and `seq` path parameter. `before_seq`, `after_seq` and `MessageCreate.reply_to_seq` carry `le=MAX_SEQ`; `MAX_SEQ` lives in `schemas/message.py`. `chat_id` and `session_id` now also have `ge=1`, so a negative value below the INTEGER range no longer reaches the database either; `0` and negatives answer 422 instead of 404. New `test_id_bounds.py` has 13 cases (chat_id on 7 routes, seq on PATCH and DELETE, both cursors, reply_to_seq, session_id); all 13 failed before the fix (500 DataError or 404) and pass now. No exception handler added. `frontend/src/api/schema.d.ts` regenerated with `gen:api`: no change.

### WR-02: A pending delete confirmation survives a chat switch and deletes the wrong message

**Files modified:** `frontend/src/pages/ChatPage.tsx`, `frontend/src/pages/ChatPage.test.tsx`
**Commit:** a7a4342
**Applied fix:** `deleting` is reset together with `target` when `chatId` changes. `remove.reset()` runs when a delete dialog opens, so an error from an earlier dialog cannot show in a later one (reset in render would update the mutation store during render). Two tests added; both fail without the fix: the dialog is gone after the route switches to chat 8 and no DELETE is sent, and a failed delete does not leak its error into a later dialog.

## Verification

Gates ran in the main checkout (not an isolated worktree), so results are reproducible from the working tree: `uv --directory backend run pytest -x -q` (326 passed), `ruff check .`, `ruff format --check .`, `mypy app` clean; `npm --prefix frontend test` (215 passed), `lint`, `build` clean.

Not changed: `skip` offset params (rooms.py, sessions.py) and `TypingTarget.chat_id` literal in `schemas/events.py` were outside the ruling.

---

_Fixed: 2026-11-28T03:35:00Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 2_
