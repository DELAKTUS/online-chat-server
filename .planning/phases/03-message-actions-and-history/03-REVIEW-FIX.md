---
phase: 03-message-actions-and-history
fixed_at: 2026-11-28T03:41:59.416Z
review_path: /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/03-message-actions-and-history/03-REVIEW.md
iteration: 3
findings_in_scope: 3
fixed: 3
skipped: 0
status: all_fixed
---

# Phase 3: Code Review Fix Report

**Fixed at:** 2026-11-28T03:41:59.416Z
**Source review:** /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/03-message-actions-and-history/03-REVIEW.md
**Iteration:** 3

**Summary:**
- Findings in scope: 3
- Fixed: 3
- Skipped: 0

IN-01 is out of scope (fix_scope critical_warning) and remains in REVIEW.md.

Verification ran in an isolated worktree (`.claude/worktrees/rf-03-...`, removed afterwards) with the main checkout's `frontend/node_modules` and `backend/.venv` linked in. Backend: ruff check, ruff format --check, mypy app, full pytest (329 passed). Frontend: full vitest (217 passed on three consecutive runs; one earlier run showed a single failure in a file this change does not touch, not reproduced), biome lint, vite build. Each new test was shown to fail without its fix. The commits were fast-forwarded onto `gsd/phase-01-runnable-stack-and-accounts`.

## Fixed Issues

### WR-01: `skip` has no upper bound, a value of 2^63 or more answers 500

**Files modified:** `backend/app/api/v1/endpoints/rooms.py`, `backend/app/api/v1/endpoints/sessions.py`, `backend/tests/test_api/test_id_bounds.py`
**Commit:** 1a13c01
**Applied fix:** Fixed by the orchestrator's ruled shape, not the REVIEW.md fix: `skip: int = Query(0, ge=0, le=2147483647)` in both list endpoints (no `MAX_SEQ`, no shared alias). New parametrized test sends `skip=2**63` to both routes and expects 422; the rooms case failed with the DataError before the fix. `schema.d.ts` regenerated with `gen:api`: no change.
**Status:** fixed

### WR-02: A committed edit answers 500 when the message is deleted before the re-read

**Files modified:** `backend/app/services/message.py`, `backend/tests/test_services/test_message.py`
**Commit:** 4e95599
**Applied fix:** In `edit_message` only, the `assert` after the re-read is now a 404 with detail "This message no longer exists" (the text the service already uses). `send` is unchanged per the ruling. New test deletes the row inside a wrapped `get_loaded` and expects 404; it failed with `AssertionError` before the fix.
**Status:** fixed: requires human verification (logic)

### WR-03: Typing names of a chat that is not on screen are never pruned and show up stale when it is opened

**Files modified:** `frontend/src/components/TypingLine.tsx`, `frontend/src/state/chatStore.ts`, `frontend/src/components/TypingLine.test.tsx`, `frontend/src/state/chatStore.test.ts` (new)
**Commit:** 074d97e
**Applied fix:** Fixed by the orchestrator's ruled shape, not the REVIEW.md fix: `TypingLine` filters out entries whose `expiresAt` has passed at render time, so no flash on first render (no mount effect). `noteTyping` builds the new list from that chat's unexpired entries. New tests: mounting with an expired entry renders an empty line; storing a new name drops the chat's expired names and leaves other chats alone. Both failed without the fix.
**Status:** fixed: requires human verification (logic)

## Found while verifying the fixes

**Flaky test:** `frontend/src/components/RightPanel.test.tsx` > "RightPanel leave room" > "leaves, drops the room from the caches and lands on the catalog with a notice" (failed at the `["members", 7]` assertion with the four members).
**Cause:** confirmed. `LeaveRoom`'s `onSuccess` removes the `["members", 7]` query while the `RightPanel` observing it is still mounted, so the observer re-creates the query and requests `/api/v1/chats/7/members` again. `mockApi` kept answering 200 with the members after the leave, which the real server cannot do for a non-member (it answers 403). When that answer landed before the assertions, the cache was full again.
**Evidence:** a temporary probe (removed) wrote the fetch order of every failing run. All 3 failures showed the same sequence: `GET /users/me`, `GET /chats/`, `GET /chats/7/members`, `POST /rooms/7/leave`, then a second `GET /chats/7/members`.
**Failure rate before:** 0 of 60 runs of the file alone; 0 of 90 with 6 files run in parallel; 3 of 40 full-suite runs with 5 suites running at once.
**Fix (commit f5f41d3):** test double only. After a successful leave, `mockApi` answers the members request with 403 and a `detail` body. The assertion is unchanged; no waits or retries; no application code changed.
**Failure rate after:** 0 of 60 runs of the file alone; 0 of 40 full-suite runs under the same 5-way load. Full vitest 217 passed, biome lint clean, vite build ok.
**Mutation check:** with the `removeQueries({ queryKey: ["members", chatId] })` line removed from `RightPanel.tsx` the test fails; the line was restored (`git status` clean for that file).

---

_Fixed: 2026-11-28T03:41:59.416Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 3_
