---
phase: 01-runnable-stack-and-accounts
fixed_at: 2026-11-27T14:17:34.554Z
review_path: .planning/phases/01-runnable-stack-and-accounts/01-REVIEW.md
iteration: 2
findings_in_scope: 2
fixed: 2
skipped: 0
status: all_fixed
---

# Phase 1: Code Review Fix Report

**Fixed at:** 2026-11-27T14:17:34.554Z
**Source review:** .planning/phases/01-runnable-stack-and-accounts/01-REVIEW.md
**Iteration:** 2

**Summary:**
- Findings in scope: 2
- Fixed: 2
- Skipped: 0

Scope was critical_warning. IN-01 to IN-08 are out of scope and remain in REVIEW.md.

**Verification:** ruff check, ruff format, mypy app and the full backend suite (131 passed) ran in an isolated worktree on a temporary branch (Docker Postgres via testcontainers). The branch was fast-forwarded and the worktree removed. Frontend untouched, so its gates were not run.

## Fixed Issues

### WR-01: Reset-request limiter can be flushed and has no per-IP cap

**Files modified:** `backend/app/services/auth.py`, `backend/tests/test_api/test_password_reset.py`
**Commit:** b31c489
**Applied fix:** `request_password_reset` now also charges `reset-request|{ip}` on `anonymous_limiter` (20 per 15 min) before the `ip|email` check. One IP can no longer mint thousands of distinct `ip|email` keys to evict its own blocked key, and cannot mail every known address without a cap. New test sends three distinct emails against a 2-per-IP limiter and expects 202, 202, 429. The eviction policy in `RateLimiter.record` was left alone: with the per-IP cap a single IP cannot reach `MAX_KEYS`.
Status: fixed: requires human verification (limiter logic).

### WR-02: Login is not bounded per IP, so unauthenticated traffic can starve every password hash behind the shared semaphore

**Files modified:** `backend/app/core/config.py`, `backend/app/core/security.py`, `backend/app/services/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_api/test_auth.py`, `backend/tests/test_core/test_security.py`
**Commit:** a2d46a5
**Applied fix:** Two bounds. (1) New `login_ip_limiter` (`LOGIN_IP_LIMIT`, default 100 per 15 min) counts every login attempt per IP, ahead of the existing `ip|email` failure limiter; the default is well above the register cap so shared reviewer addresses are not starved. (2) `hash_password` and `verify_password` now go through one `run_in_slot` helper that counts callers queued or running and answers 503 with `Retry-After` once `PASSWORD_HASH_QUEUE_LIMIT` (default 64) is reached, so the waiter queue is bounded. Tests: per-IP login cap across emails (401, 401, 429), and queue overflow refused with 503 then recovery after the blocked hashes finish.
Status: fixed: requires human verification (limiter and queue logic).

---

_Fixed: 2026-11-27T14:17:34.554Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 2_
