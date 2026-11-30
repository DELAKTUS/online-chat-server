---
phase: 01-runnable-stack-and-accounts
plan: 07
subsystem: auth
tags: [rate-limit, fastapi, sign-in, brute-force]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: AuthService.login, conftest fixtures (plan 14)
provides:
  - RateLimiter in-process sliding-window limiter, reusable for reset requests
  - Sign-in throttling per (client IP, email) with 429 and Retry-After
  - Settings LOGIN_FAILURE_LIMIT and LOGIN_FAILURE_WINDOW_SECONDS
  - autouse conftest fixture that gives each test a fresh login limiter
affects: [phase-01-password-reset, phase-01-frontend-login]

actuals:
  tokens: 2500
  tasks: 2
  commits: 4
plan_head_before: 8cc65198e38d31a1a4b25dd7d394ab4a98c7c81f
plan_head_after: 6f34db98ff2c06a9ec014fbd8ea8f41d1a48ca1d

tech-stack:
  added: []
  patterns:
    - "limiter check, then record, then verify password: recording before the Argon2 wait stops parallel requests all passing the check"
    - "tests swap module-singleton state through an autouse monkeypatch fixture"

key-files:
  created:
    - backend/app/core/rate_limit.py
    - backend/tests/test_core/__init__.py
    - backend/tests/test_core/test_rate_limit.py
  modified:
    - backend/app/core/config.py
    - backend/app/services/auth.py
    - backend/tests/conftest.py
    - backend/tests/test_api/test_auth.py

key-decisions:
  - "Sign-in limit is 5 failures per 300 s per (client IP, email), key built from the email string whether or not an account exists"
  - "The limiter check runs before any password work, so a correct password during a block is refused too"
  - "retry_after waits for the count to drop below the limit (stamps[-limit]), not for the oldest stamp, so it stays right if a key ever holds more than limit stamps"

requirements-completed: [AUTH-12]

coverage:
  - id: D1
    description: "Sliding-window RateLimiter: threshold, window edge, Retry-After rounding, clear, key sweep"
    requirement: AUTH-12
    verification:
      - kind: unit
        ref: "backend/tests/test_core/test_rate_limit.py"
        status: pass
    human_judgment: false
  - id: D2
    description: "Sign-in answers 429 with Retry-After after 5 failures per (IP, email); success clears; other IP and other email unaffected"
    requirement: AUTH-12
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_login_is_refused_after_five_failures_even_with_the_right_password"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_successful_login_clears_the_failure_count"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_block_is_per_client_ip_and_email"
        status: pass
    human_judgment: false

duration: 3 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 07: Sign-in rate limiting Summary

**In-process sliding-window RateLimiter throttles POST /auth/login to 5 failures per 300 s per (client IP, email), answering 429 with an integer Retry-After, cleared on success.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-27T12:54:15Z
- **Completed:** 2026-11-27T12:57:00Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- RateLimiter (stdlib, deque of monotonic stamps per key): stamps at or past the window stop counting, Retry-After rounds up and is at least 1, clear drops one key, expired keys are swept past MAX_KEYS
- Login checks the limiter before hashing, records the attempt before the password check, clears on success; 429 detail "Too many sign-in attempts. Try again in N seconds."
- Block keyed on the pair, so another IP or another email still signs in
- Autouse fixture replaces auth_service.login_limiter per test, so no state leaks

## Task Commits

1. **Task 1: RateLimiter** - `384a191` (test), `5afa4dd` (feat)
2. **Task 2: Throttle failed sign-ins** - `dea398a` (test), `6f34db9` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `backend/app/core/rate_limit.py` - RateLimiter, MAX_KEYS
- `backend/tests/test_core/test_rate_limit.py` - limiter tests under a patched monotonic clock
- `backend/app/core/config.py` - LOGIN_FAILURE_LIMIT, LOGIN_FAILURE_WINDOW_SECONDS
- `backend/app/services/auth.py` - login_limiter wiring in login
- `backend/tests/conftest.py` - fresh_login_limiter autouse fixture
- `backend/tests/test_api/test_auth.py` - throttle behaviour tests

## Decisions Made
See key-decisions. K020 checks done and restored: window comparison `>=` to `>` fails the edge test; disabling the sweep fails the sweep test; `stamps[-limit]` to `stamps[0]` fails the over-limit test; dropping `int` rounding up fails the rounding test; removing `clear` fails the success-clears test; keying on email only or IP only fails the per-pair test.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] retry_after uses the stamp that frees a slot, not the oldest stamp**
- **Found during:** Task 1
- **Issue:** Using the oldest stamp reports too short a wait if a key ever holds more than limit stamps
- **Fix:** `stamps[-limit]`, plus a test with limit 2 and three stamps
- **Files modified:** backend/app/core/rate_limit.py, backend/tests/test_core/test_rate_limit.py
- **Commit:** 5afa4dd

**2. [Rule 3 - Blocking] RED commit for Task 1 carries a skeleton limiter**
- **Found during:** Task 1
- **Issue:** A test importing a missing module fails at collection, which is not a valid RED
- **Fix:** Skeleton RateLimiter (no-op retry_after and clear) in the test commit so each test fails on its assertion; replaced in the feat commit
- **Commit:** 384a191

---

**Total deviations:** 2 auto-fixed (1 missing critical, 1 blocking)
**Impact on plan:** None on behaviour; one extra test.

## Issues Encountered
Only the first Task 2 test fails in RED; the clear and per-pair tests pass with no limiter, so their coverage rests on the K020 mutations above.

## Known Stubs
None

## Threat Flags
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
RateLimiter is ready for the reset-request limiter in plan 15 (3 per 900 s keyed on the email). The concurrency truth (record before verify) is guaranteed by ordering and reviewed in code, since the savepoint test client cannot issue truly parallel requests.

## Verification
- `uv run pytest -q`: 94 passed; ruff check, ruff format --check and mypy app clean

## Self-Check: PASSED
