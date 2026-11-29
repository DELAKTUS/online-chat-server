---
phase: 03
fixed_at: 2026-11-29T09:32:00Z
review_path: /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/03-message-actions-and-history/03-REVIEW.md
iteration: 1
findings_in_scope: 3
fixed: 3
skipped: 0
status: all_fixed
---

# Phase 03: Code Review Fix Report

**Fixed at:** 2026-11-29T09:32:00Z
**Source review:** /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/03-message-actions-and-history/03-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 3 (WR-05, WR-06, WR-07)
- Fixed: 3
- Skipped: 0

IN-02 and IN-03 are out of scope (fix_scope critical_warning) and remain in REVIEW.md.

**Where verification ran:** main checkout (`/Users/razmik.zakharyan/Desktop/Chat`), no worktree. The orchestrator asked for edits and commits in the shared working tree, with only `scripts/history_prepend_frames.mjs` staged by explicit path. Before each commit `git diff --cached --name-only` listed only that path. The `chat-uat3` stack on port 8083 was left running.

## Fixed Issues

### WR-05: Missing or non-numeric pages argument exits 0 with "ok" and zero pages measured

**Files modified:** `scripts/history_prepend_frames.mjs`
**Commit:** fe8df58
**Applied fix:** Argument validation right after `wanted` is computed, before Chrome starts. It prints a usage line and exits 2 when an argument is missing, the scenario is not `idle-js` or `wheel-burst`, or pages is not an integer >= 1.
**Verification (all print the usage line, none print `ok`):**
- `node scripts/history_prepend_frames.mjs` -> exit 2
- `node scripts/history_prepend_frames.mjs http://localhost:8083/chats/2 a@b.c x idle-js abc` -> exit 2
- `... idle-js 0` -> exit 2
- `... nope 5` -> exit 2
- `node --check` -> exit 0

### WR-06: A row that jumps out of the DOM is treated as "no shift"

**Files modified:** `scripts/history_prepend_frames.mjs`
**Commit:** 3f758da
**Applied fix:** After the response, a null reference-row sample now scores `Infinity` instead of being dropped. The `shifted` log line prints `gone` instead of `Infinity`.
**Verification:** one-off `node -e` (not committed) that pulled the `dys`/`return` lines out of the script and scored synthetic pages (exit 0):
- all post-response samples null -> `max` and `last` are Infinity (JSON shows null), so `shifted: true` and `lasting: true`
- row mounted, dy 1 then 0 -> `{max: 1, last: 0}`, passes
- `node --check` -> exit 0

### WR-07: Uncaught exceptions and console errors are counted but never fail the check

**Files modified:** `scripts/history_prepend_frames.mjs`
**Commit:** 0ff5fd9
**Applied fix:** One inline gate before the `measured` check. It returns "page reported errors" when `exceptions` or `consoleErrors` is non-empty, or when any window error does not start with `ResizeObserver loop`. The reviewer's `unexpected` variable was inlined (single use).
**Verification (no regression):**
- `node scripts/history_prepend_frames.mjs http://localhost:8083/chats/2 alice@example.com 'Passw0rd!123' idle-js 5` -> exit 0
- Output: `pages 5 measured 5 shifted 0 lasting 0 window_errors 7 console_errors 0 exceptions 0`, then `window_error x7: ResizeObserver loop completed with undelivered notifications.`, then `ok   history-prepend-frames`
- The ResizeObserver window errors stayed tolerated. Login answered 200, so no e-mail lookup was needed.
- The failing branch (an exception or console error) was not triggered live, since the stack gave none. The gate is a plain length and prefix check.

---

_Fixed: 2026-11-29T09:32:00Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
