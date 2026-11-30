---
phase: 01-runnable-stack-and-accounts
fixed_at: 2026-11-27T14:22:41.022Z
review_path: .planning/phases/01-runnable-stack-and-accounts/01-REVIEW.md
iteration: 3
findings_in_scope: 1
fixed: 1
skipped: 0
status: all_fixed
---

# Phase 1: Code Review Fix Report

**Fixed at:** 2026-11-27T14:22:41.022Z
**Source review:** .planning/phases/01-runnable-stack-and-accounts/01-REVIEW.md
**Iteration:** 3

**Summary:**
- Findings in scope: 1
- Fixed: 1
- Skipped: 0

## Fixed Issues

### WR-01: Sign-in attempts refused with 503 count as failed passwords

**Files modified:** `backend/app/core/rate_limit.py`, `backend/app/services/auth.py`, `backend/tests/test_api/test_auth.py`, `backend/tests/test_core/test_rate_limit.py`
**Commit:** fab17e2
**Status:** fixed: requires human verification (limiter logic)
**Applied fix:** Added `RateLimiter.refund(key)`, which pops the latest stamp and drops an empty key. `login` wraps `verify_password` and, on the queue-full `HTTPException`, refunds both `login_ip_limiter` and `login_limiter` before re-raising. Tests: `test_login_refused_for_a_busy_queue_does_not_count_as_a_failed_password` (three 503s then a 200, fails without the fix with `[503, 503, 429]`) and `test_refund_takes_back_the_latest_attempt`.

## Verification

Run in an isolated worktree (removed afterwards, branch fast-forwarded). Full backend suite 133 passed; ruff check, ruff format --check and mypy clean. Frontend untouched, not run.

## Out of scope

IN-01 to IN-10 are Info and stay in REVIEW.md (`fix_scope: critical_warning`); IN-01 is a necessity finding.

---

_Fixed: 2026-11-27T14:22:41.022Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 3_
