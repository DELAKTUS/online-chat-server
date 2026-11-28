---
phase: 04
fixed_at: 2026-11-28T17:46:38Z
review_path: .planning/phases/04-presence-and-unread-indicators/04-REVIEW.md
iteration: 1
findings_in_scope: 4
fixed: 3
skipped: 1
status: partial
---

# Phase 04: Code Review Fix Report

**Fixed at:** 2026-11-28T17:46:38Z
**Source review:** `.planning/phases/04-presence-and-unread-indicators/04-REVIEW.md`
**Iteration:** 1

**Summary:**

- Findings in scope: 4
- Fixed: 3
- Skipped: 1

## Fixed Issues

### WR-02: a DB error inside `mark_read` kills the WebSocket

**Status:** fixed: requires human verification
**Files modified:** `backend/app/realtime/ws.py`, `backend/tests/test_realtime/test_read.py`, `backend/tests/test_realtime/test_typing.py`
**Commit:** `abee66d`
**Applied fix:** Retries a `SQLAlchemyError` once through a new short-lived session. A second read failure logs and closes the socket with 1011 so reconnect re-syncs the optimistically advanced cursor. A typing eligibility DB failure logs, drops only that signal, and keeps the socket open.

### WR-03: one exception in a sweep permanently stops AFK and first-activity transitions

**Status:** fixed
**Files modified:** `backend/app/realtime/presence.py`, `backend/tests/test_core/test_lifespan.py`, `backend/tests/test_realtime/test_presence.py`
**Commit:** `5741887`
**Applied fix:** Logs a failed sweep and continues on the next interval. Records a status as published after fan-out succeeds, so a later sweep can retry a failed transition.

### WR-04: the plan check measures unread and cursor queries after the cursor was already moved

**Status:** fixed
**Files modified:** `backend/app/repositories/chat_member.py`, `scripts/explain_plans.py`
**Commit:** `8465237`
**Applied fix:** Restores the seeded cursor to zero after capturing the statements. Orders the capped unread scan by sequence so PostgreSQL can follow the existing chat/sequence index. The cap, author filter, and returned counts stay the same.

## Skipped Issues

### WR-01: `read` frames are not rate limited and each one opens a DB session

**File:** `backend/app/realtime/ws.py`
**Reason:** Deferred pending a read-frame rate-limit policy. The suggested client-sequence cache can suppress a valid cursor advancement after server clamping or a failed write.
**Original issue:** Read frames can repeatedly open a DB session and perform membership, cursor-update, and count work.

## Verification

- `uv --directory backend run pytest -q tests/test_realtime/test_read.py tests/test_realtime/test_typing.py` — 23 passed.
- `pytest -q tests/test_core/test_lifespan.py tests/test_realtime/test_presence.py` — both new recovery checks failed without the fix and all 14 focused tests passed with it.
- `scripts/explain_plans.py` on a freshly migrated PostgreSQL 18 container — the cursor-zero baseline failed on two sequential scans of `messages`. With the query fix both use `uq_messages_chat_seq`, the cursor UPDATE matched one row, and the script reports `EXPLAIN OK`.
- Full backend `pytest -x -q` — 529 passed. Ruff, mypy, and `git diff --check` passed.
- `npm --prefix frontend test -- src/ws/socket.test.ts src/pages/ChatPage.test.tsx` — 82 passed.
- Live browser verification remains pending.

---

_Fixed: 2026-11-28T17:46:38Z_
_Iteration: 1_
