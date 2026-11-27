---
phase: 02-realtime-room-chat
plan: 06
subsystem: auth
tags: [sessions, websocket, fastapi, hub]
requires:
  - phase: 02-realtime-room-chat
    provides: hub.close_session, hub.close_user, run_after_commit, ws_connect fixture
provides:
  - DELETE /api/v1/sessions/{session_id}
  - socket close 4401 on every path that ends a session
  - handshake session re-check after register
affects: [sessions screen, account deletion]
actuals:
  tokens: 9000
  tasks: 2
  commits: 2
plan_head_before: 2a05ffcba83882159a03a0c1bb4b90e810e0fa45
plan_head_after: 2a7618b1ca7fdea39ef9366ef340fcf5abe0d8ab
tech-stack:
  added: []
  patterns: [commit then run_after_commit close, handshake re-read after register]
key-files:
  created: []
  modified:
    - backend/app/repositories/user_session.py
    - backend/app/services/session.py
    - backend/app/api/v1/endpoints/sessions.py
    - backend/app/realtime/ws.py
    - backend/app/services/auth.py
    - backend/tests/test_api/test_sessions.py
    - backend/tests/test_realtime/test_ws.py
    - backend/tests/test_api/test_auth.py
    - backend/tests/test_api/test_password_reset.py
key-decisions:
  - "end_session delegates to logout so one code path deletes, commits and closes sockets"
  - "Session expiry while a socket is open: no timer; next REST call answers 401"
requirements-completed: [SESS-02]
coverage:
  - id: D1
    description: "DELETE /sessions/{id} ends one own session and closes only its sockets with 4401"
    requirement: SESS-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_sessions.py#test_deleting_another_session_closes_only_its_sockets"
        status: pass
    human_judgment: false
  - id: D2
    description: "Another user's or unknown session id answers 404 and closes nothing; no cookie answers 401"
    requirement: SESS-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_sessions.py#test_deleting_another_users_session_is_a_404_and_closes_nothing"
        status: pass
    human_judgment: false
  - id: D3
    description: "Handshake refuses before accept when the session was logged out between lookup and register"
    requirement: SESS-02
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_ws.py#test_logout_committing_between_lookup_and_register_leaves_no_open_socket"
        status: pass
    human_judgment: false
  - id: D4
    description: "Sign-out closes its session's sockets; password reset closes every socket of the user"
    requirement: SESS-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_auth.py#test_logout_closes_only_the_signing_out_sessions_sockets"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_password_reset.py#test_confirm_closes_every_socket_of_the_user"
        status: pass
    human_judgment: false
duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 06: Session logout closes sockets Summary

**DELETE /sessions/{id} scoped to the caller, with 4401 socket closes after commit on Sessions-screen logout, sign-out and password reset, plus a handshake re-check that closes the logout race.**

## Performance

- **Duration:** 4 min
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments
- `DELETE /api/v1/sessions/{session_id}`: 204, 404 for unknown or another user's id (scoped query), 401 without cookie
- `SessionService.logout` and `end_session` delete, commit, then `run_after_commit` closes that session's sockets with 4401; `end_session` reuses `logout`
- Handshake re-reads the session after `hub.register` and refuses before accept when gone, so a socket cannot outlive a concurrent logout
- `confirm_password_reset` closes every socket of the user with 4401 after commit

## Task Commits

1. **Task 1: Log out one of my sessions by id and close its sockets** - `576274e` (feat)
2. **Task 2: Sign-out and password reset close sockets** - `2a7618b` (feat)

## Call-site audit (K021)

- `session_service.logout`: `endpoints/auth.py` (sign-out) and `SessionService.end_session`; both close sockets via `logout`.
- `user_session_repository.delete_by_user`: only `AuthService.confirm_password_reset`; now closes via `hub.close_user`.
- `password_reset_repository.delete_by_user` is a different repository and ends no session.

## K020 mutation proofs (each turned its tests red, then restored)

- Drop `hub.close_session` call: 4401 tests in test_sessions, test_ws and test_auth fail (timeout)
- Drop handshake re-check: `test_logout_committing_between_lookup_and_register_leaves_no_open_socket` fails
- Drop `user_id` scope in `get_for_user`: `test_deleting_another_users_session_is_a_404_and_closes_nothing` fails (204)
- Drop `hub.close_user` call: `test_confirm_closes_every_socket_of_the_user` fails

## Decisions Made
- The API allows ending the caller's current session; the Sessions screen hides its button.
- No expiry timer for open sockets; the next REST call answers 401.

## Deviations from Plan

**1. [Rule 3 - Blocking] Sequential socket opens in tests**
- **Found during:** Task 2
- **Issue:** opening two handshakes concurrently on the shared test session hung the second accept
- **Fix:** tests await each accept before opening the next socket
- **Files modified:** backend/tests/test_api/test_auth.py, backend/tests/test_api/test_password_reset.py

**2. Task 1 also implemented the `logout` close** (Task 2's scope) because `end_session` delegates to `logout`; Task 2's commit adds the reset close and the sign-out and reset tests.

**Total deviations:** 1 auto-fixed (Rule 3), 1 ordering note. **Impact:** none on behavior.

## Issues Encountered
None

## Known Stubs
None

## Next Phase Readiness
Backend for SESS-02 is done; the Sessions screen can call the DELETE endpoint (button hidden for the current session).

## Self-Check: PASSED
- 196 backend tests pass; ruff and mypy clean; commits 576274e and 2a7618b on HEAD ancestry.

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*
