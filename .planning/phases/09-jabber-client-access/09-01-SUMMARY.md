---
phase: 09-jabber-client-access
plan: 01
subsystem: auth
tags: [xmpp, ejabberd, extauth, fastapi, rate-limit, argon2]
requires:
  - phase: 01-runnable-stack-and-accounts
    provides: argon2 password store, DUMMY_HASH, RateLimiter, AuthService limiters
provides:
  - "POST /internal/xmpp/auth answering ejabberd extauth auth, isuser and removeuser from the web password store"
  - "AuthService.check_xmpp with its own per-username failure limiter"
  - "XMPP_AUTH_SECRET setting (default chat-xmpp-extauth-secret)"
affects: [09-02, 09-08, 09-10]
actuals:
  tokens: 14000
  tasks: 2
  commits: 3
plan_head_before: cbc5f1e4d256f3b06a5b794e78f84a163a6d8697
plan_head_after: 7791e8efb0b8aea0faad9acd2a739e5a4dca5a66
tech-stack:
  added: []
  patterns:
    - "internal shared-secret router mounted outside /api with include_in_schema=False"
key-files:
  created:
    - backend/app/schemas/xmpp.py
    - backend/app/api/internal.py
    - backend/tests/test_api/test_xmpp_auth.py
  modified:
    - backend/app/core/config.py
    - backend/app/main.py
    - backend/app/services/auth.py
    - backend/tests/conftest.py
key-decisions:
  - "Route path /internal/xmpp/auth with header X-Xmpp-Auth-Secret; wrong secret answers 403"
  - "check_xmpp lives on AuthService beside the web limiters it mirrors"
  - "Blocked or failed Jabber attempts answer 200 false; a busy hash pool answers 503 and is refunded"
requirements-completed: [XMPP-01]
coverage:
  - id: D1
    description: "Extauth auth answers true for the web password (any username case) and false for wrong password or unknown user via DUMMY_HASH"
    requirement: XMPP-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_xmpp_auth.py#test_auth_accepts_web_password"
        status: pass
    human_judgment: false
  - id: D2
    description: "Route needs the shared secret and is absent from the public OpenAPI schema and nginx"
    requirement: XMPP-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_xmpp_auth.py#test_auth_without_secret_is_forbidden"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_xmpp_auth.py#test_internal_route_is_not_in_public_schema"
        status: pass
    human_judgment: false
  - id: D3
    description: "Per-username Jabber failure limit, 503 refund, isuser/removeuser answers, write ops rejected with 422"
    requirement: XMPP-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_xmpp_auth.py#test_sixth_attempt_after_five_failures_is_blocked_without_hashing"
        status: pass
    human_judgment: false
duration: 4min
completed: 2026-11-29
status: complete
---

# Phase 9 Plan 01: Extauth Backend Route Summary

**Shared-secret POST /internal/xmpp/auth answers ejabberd's auth, isuser and removeuser questions from the web argon2 password store, with a per-username Jabber failure limiter and 503 refund.**

## Performance

- **Duration:** 4 min
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- Extauth `auth` verifies the lowercased username against the web hash, using DUMMY_HASH for unknown users so the answer and work match a wrong password.
- Route is guarded by `secrets.compare_digest` on `X-Xmpp-Auth-Secret`, mounted outside `/api` with `include_in_schema=False`; nginx has no `/internal` location.
- `AuthService.xmpp_limiter` (key `xmpp|username`, 5 per 300 s) blocks a username's Jabber login without hashing; success clears it; a hash-pool 503 refunds the attempt; web limiters untouched.
- `isuser` and `removeuser` answer from the users table; `setpass` and `tryregister` fail the op enum with 422 and write nothing.

## Task Commits

1. **Task 1: tracer, extauth auth from the web hash** - `9bc2920` (feat)
2. **Task 2 RED: failing limiter, refund and account-question tests** - `117d865` (test)
3. **Task 2 GREEN: limiter, refund, isuser, removeuser** - `7791e8e` (feat)

## Files Created/Modified
- `backend/app/schemas/xmpp.py` - XmppAuthOp, XmppAuthRequest, XmppAuthResult
- `backend/app/api/internal.py` - router, require_xmpp_secret, POST /auth
- `backend/app/services/auth.py` - xmpp_limiter, check_xmpp
- `backend/app/core/config.py` - XMPP_AUTH_SECRET
- `backend/app/main.py` - internal router mount
- `backend/tests/test_api/test_xmpp_auth.py` - 17 endpoint tests
- `backend/tests/conftest.py` - fresh xmpp_limiter per test

## Decisions Made
- Path, header and 403 on a wrong secret as the plan set them; `app/api/internal.py` is a module because it holds one route.
- check_xmpp sits on AuthService (K010) next to the web limiters and the conftest fixture that resets them.

## Deviations from Plan

None - plan executed exactly as written.

Recorded K001 departures required by the plan: the route has no `current_user` (the shared secret guards it), and it lives in `app/api/internal.py` with its own `include_router` because it must stay outside `/api`.

K020 mutation proof: dropping the secret dependency fails the 403 tests; dropping the limiter check or the refund fails the lockout and refund tests; recording into `login_limiter` fails the separate-limiter test (an assertion that `login_limiter.stamps == {}` was added because the web login alone could not detect that mutation).

## Issues Encountered

None. RED for the 503 refund test failed on `AttributeError` for `xmpp_limiter` (limiter absent), the other five RED tests failed on assertions. Full backend suite: 917 passed.

## Known Stubs

None.

## Threat Flags

None. T-09-04 (anyone can lock a user's Jabber login with 5 wrong passwords) is accepted per D-04; the default secret is public in the repo and the route is reachable only inside the compose network (T-09-05).

## Next Phase Readiness
Plan 02 can point ejabberd's extauth script at `/internal/xmpp/auth` using the same `XMPP_AUTH_SECRET` literal as its compose default.

## Self-Check: PASSED
