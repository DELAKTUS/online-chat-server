---
phase: 08-account-deletion-and-release-readiness
plan: 01
subsystem: api
tags: [fastapi, sqlalchemy, postgres, row-locks, websocket, account-deletion]

requires:
  - phase: 06-room-moderation-and-deletion
    provides: RoomService.delete_write_step, hub.close_user, run_after_commit
provides:
  - DELETE /api/v1/users/me (password-confirmed, 204, session cookie cleared)
  - GET /api/v1/users/me/owned-rooms (chat_id, name, member_count from one grouped query)
  - UserService.delete_account with lock order rooms+chats, then users row, then lock-free owned re-read, 3-attempt retry, 409 on exhaustion
affects: [08-04, 08-05, 08-06, 08-08]

actuals:
  tokens: 4284
  tasks: 2
  commits: 2
plan_head_before: 08bf15c6f64a2db6b93c810e2a69ba340d881f88
plan_head_after: b8a726250c8db80c320988906c6fb9b5b30367d1

tech-stack:
  added: []
  patterns:
    - "Lock order for a multi-row delete: child rows FOR UPDATE in id order, then the parent row, then a lock-free re-read; a mismatch rolls back and restarts the attempt"
    - "Each after-commit step in its own run_after_commit call so one failure never skips the next"

key-files:
  created: []
  modified:
    - backend/app/schemas/user.py
    - backend/app/repositories/user.py
    - backend/app/repositories/room.py
    - backend/app/services/user.py
    - backend/app/api/v1/endpoints/users.py
    - backend/tests/test_api/test_users.py

key-decisions:
  - "Lock order option (a): owned rooms+chats rows first in chat_id order, then the users row, then a lock-free re-read; a room created in between restarts the attempt"
  - "DELETE /api/v1/users/me with a JSON body {current_password}; wrong password is 403, never 401"
  - "Bounded retry of 3 attempts (room mid-creation or DeadlockDetected), then 409"

requirements-completed:
  - AUTH-10

coverage:
  - id: D1
    description: "A signed-in user deletes their account with their current password: owned rooms with messages and files, sessions and sockets end, members get membership.revoked cause deleted"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_delete_account_removes_the_user_and_the_owned_room_and_tells_everyone"
        status: pass
    human_judgment: false
  - id: D2
    description: "A wrong or invalid password changes nothing (403, 422)"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_delete_account_with_a_wrong_password_changes_nothing"
        status: pass
    human_judgment: false
  - id: D3
    description: "A failed after-commit step is logged and does not skip the next step or fail the request"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_a_failing_socket_close_does_not_skip_the_room_work_or_fail_the_request"
        status: pass
    human_judgment: false
  - id: D4
    description: "A room that keeps appearing after the user lock exhausts 3 attempts and answers 409 with nothing changed"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_a_room_that_keeps_appearing_after_the_user_lock_ends_in_409_and_changes_nothing"
        status: pass
    human_judgment: false
  - id: D5
    description: "Owned-rooms summary returns names and member counts from one grouped query"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_owned_rooms_lists_each_owned_room_with_its_member_count"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_users.py#test_owned_rooms_runs_one_member_count_statement_however_many_rooms_are_owned"
        status: pass
    human_judgment: false

duration: 5min
completed: 2026-11-29
status: complete
---

# Phase 08 Plan 01: Account Deletion Backend Summary

**DELETE /api/v1/users/me deletes the account after a password re-check: owned rooms go through RoomService.delete_write_step, one commit, sockets close with 4401, members get membership.revoked; a lock order with a bounded retry guards the cascade, and GET /api/v1/users/me/owned-rooms feeds the confirmation dialog from one grouped query.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-29T08:50:36Z
- **Completed:** 2026-11-29T08:55:53Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- AUTH-10 backend end to end: password-confirmed deletion, owned rooms deleted with messages, attachment rows and blobs, sessions and sockets ended after the commit.
- Lock order that never locks a room or chat row after the users row: `lock_owned` (rooms and chats FOR UPDATE by chat_id), `UserRepository.lock`, then `owned_chat_ids` without a lock; a mismatch rolls back and restarts, a DeadlockDetected restarts, three failed attempts answer 409.
- Owned-rooms summary (chat_id, name, member_count) from one grouped query; the statement count does not grow with the number of owned rooms.

## Task Commits

1. **Task 1: Tracer part 1, delete account** - `6ef128f` (feat)
2. **Task 2: Owned-rooms summary** - `b8a7262` (feat)

**Plan metadata:** committed with this summary (docs)

## Tracer verification

The tracer slice was re-verified end to end by the plan's automated command (users, room-delete and openapi tests, ruff, mypy) before Task 2 expanded it; the full backend suite then passed (832 passed).

## Files Created/Modified
- `backend/app/schemas/user.py` - AccountDelete, OwnedRoom
- `backend/app/repositories/user.py` - UserRepository.lock (users row FOR UPDATE)
- `backend/app/repositories/room.py` - lock_owned, owned_chat_ids, owned_summary
- `backend/app/services/user.py` - delete_account, owned_rooms
- `backend/app/api/v1/endpoints/users.py` - DELETE /me, GET /me/owned-rooms
- `backend/tests/test_api/test_users.py` - deletion, wrong password, 422, no-room, after-commit isolation, 409 exhaustion, owned-rooms and statement-count tests

## Mutation proofs (K020)
- Removing the `verify_password` check: the wrong-password test fails (`assert 204 == 403`).
- Putting the socket close and the room work in one `run_after_commit` call: the broken-hub test fails (bob's `membership.revoked` never arrives, `TimeoutError`).
- Removing the rollback-and-restart on `set(owned) != set(locked)`: the 409 test fails (`assert 204 == 409`).
- Restricting the member count to admins: the owned-rooms count test fails.
- Counting members with one query per owned room: the statement-count test fails (`assert 4 == 2`).

## Decisions Made
- Lock order option (a) from RESEARCH Pitfall 1 as planned: it needs no change to the Phase 2 and 6 services.
- The ORM `remove` of the user issues only the users DELETE (the user has no ORM relationships), so no core delete was needed.
- Not claimed deadlock-free: cascade deadlocks against a writer holding one of the user's child rows are recorded in the plan and proved by plan 05 races.

## Deviations from Plan

None - plan executed exactly as written.

The statement-count test counts only `SELECT` statements, because the first request after a commit in the savepoint-joined test session also records a `SAVEPOINT` statement unrelated to the endpoint.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 04 can add member.left, user.deleted and invitation.deleted to the same after-commit chain in `UserService.delete_account`.
- Plan 08 can build the Profile page on DELETE /api/v1/users/me and GET /api/v1/users/me/owned-rooms; plan 05 races 5h and 5i prove the restart and deadlock retry under real interleavings; plan 06 runs EXPLAIN on `owned_summary`.

## Self-Check: PASSED
