---
phase: 03-message-actions-and-history
reviewed: 2026-11-29T09:30:00Z
depth: standard
files_reviewed: 2
files_reviewed_list:
  - frontend/src/components/MessageList.tsx
  - scripts/history_prepend_frames.mjs
findings:
  critical: 0
  warning: 3
  info: 2
  total: 5
  necessity: 0
status: issues_found
---

# Phase 3: Code Review Report (incremental, after 03-12)

**Reviewed:** 2026-11-29T09:30:00Z
**Depth:** standard
**Files Reviewed:** 2
**Status:** issues_found

## Summary

Scope: commit 2f66056. `MessageList.tsx` gained `skipAnimationFrameInResizeObserver` (prop exists in react-virtuoso 4.18.24 typings, line 1912). It does not interact badly with the other props: `followOutput`, `alignToBottom`, the `firstItemIndex` anchor and the rAF-based delete-above-view restore are unchanged. No bug found in the one-line change. Known side effect (about one "ResizeObserver loop completed with undelivered notifications" window error per page) is recorded in 03-12-SUMMARY.md. The app has no global error handler, so it only adds console noise.

The accepted residual (about 1 in 80 wheel-scrolled pages stays shifted 42 px under host load, user decision 2026-11-29, backlog 999.1) is not re-raised.

Findings are all in the new check script. It can report `ok` when it did not measure what it claims.

## Warnings

### WR-05: Missing or non-numeric pages argument exits 0 with "ok" and zero pages measured

**File:** `scripts/history_prepend_frames.mjs:11`, `:58`, `:161`
**Issue:** `wanted = Number(pagesArg)` is `NaN` when the argument is absent or not a number. Then `Date.now() - started < wanted * 3000 + 30000` is `Number < NaN`, which is false, so the scroll loop never runs. `pages` is `[]`. `measured.length < wanted` is `0 < NaN`, which is false. `shifted` and `lasting` are empty, so `main()` returns `null` and the script prints `ok   history-prepend-frames` and exits 0. A pages value of `0` does the same. A scenario other than `idle-js` or `wheel-burst` (including a missing one) is a hot loop of two CDP evaluations with no sleep until the time cap, then fails with the misleading "measured 0 of N".
**Fix:** Validate arguments before launching Chrome.
```js
const wanted = Number(pagesArg);
if (!chatUrl || !email || !password || !["idle-js", "wheel-burst"].includes(scenario) || !Number.isInteger(wanted) || wanted < 1) {
  console.log("usage: history_prepend_frames.mjs <chat-url> <email> <password> <idle-js|wheel-burst> <pages>");
  process.exit(2);
}
```

### WR-06: A row that jumps out of the DOM is treated as "no shift"

**File:** `scripts/history_prepend_frames.mjs:23` (sampler `refTop`), `:157-158` (`dys` filter and `max`/`last`)
**Issue:** `refTop` returns `null` when the reference row is not mounted. The result builder drops those samples (`y !== null`). If a prepend moves the list so far that Virtuoso unmounts the reference row (the largest possible shift), every post-response sample is `null`, `dys` is empty, and the page gets `max: 0, last: 0`, so it passes as a perfect landing. The check is blind to its worst failure, and a page where the row vanishes also still counts toward `measured`.
**Fix:** Score a missing reference after the response as a failure instead of skipping it.
```js
const dys = p.late
  .filter(([t]) => t >= p.tResp)
  .map(([, y]) => (y === null ? Infinity : Math.abs(y - p.refY0)));
```
Print `gone` instead of `Infinity` in the `shifted` line.

### WR-07: Uncaught exceptions and console errors are counted but never fail the check

**File:** `scripts/history_prepend_frames.mjs:153-163`
**Issue:** 03-12-SUMMARY.md says window errors are "within the 2 x measured gate" and that the script gates on `console_errors` and `exceptions`. The script has no such gate. It prints the three counts and returns a failure only for `measured < wanted`, `shifted` or `lasting`. A run in which the page throws React exceptions or logs errors still prints `ok`. The expected ResizeObserver loop errors are the only entries that should be tolerated.
**Fix:** Fail on `exceptions.length` and `consoleErrors.length`. Filter the known ResizeObserver message out of `windowErrors`, and fail on the rest:
```js
const unexpected = windowErrors.filter((m) => !m.startsWith("ResizeObserver loop"));
if (exceptions.length || consoleErrors.length || unexpected.length) return "page reported errors";
```

## Info

### IN-02: Chrome crash hangs the script; credentials go in argv; app constants are duplicated

**File:** `scripts/history_prepend_frames.mjs:103`, `:8`, `:6`
**Issue:** (a) No `ws.onclose` handler and no timeout on `send`. If Chrome dies mid-run, pending replies never settle and the script hangs instead of failing. (b) The password is a positional argument, visible in `ps` and shell history. Read it from an environment variable, as `THROTTLE` already is. (c) `limit=50` in the fetch filter duplicates `PAGE_SIZE` in `frontend/src/chats/messages.ts`. A change there makes the script fail with "measured 0 of N" and no hint at the cause. The login path is hardcoded in the same way.
**Fix:** Reject all entries in `replies` from `ws.onclose`. Take the password from `process.env`. Match on `before_seq` alone.

### IN-03: Check is hand-run only and needs a seeded stack that nothing states

**File:** `scripts/history_prepend_frames.mjs:1`
**Issue:** The script needs a stack with the long-history seed (more than `wanted` older pages) and macOS Chrome at a fixed path. This is stated only in the plan and summary. If history runs out, `startReached` never fires and the run ends with "measured 0 of N before the time cap", which looks like a tool failure. Per K020 the prop has no automated test. The summary records the re-run trigger, but the script prints no usage text, so the next person has no pointer in the repo.
**Fix:** Print the usage and precondition in the WR-05 usage line (one line). Add a message such as "history exhausted" when `hasOlder` is false.

---

_Reviewed: 2026-11-29T09:30:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
