---
phase: 08-account-deletion-and-release-readiness
plan: 05
subsystem: testing
tags: [postgres, row-locks, race-tests, account-deletion, fastapi]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: delete_account lock order, restart and deadlock retry (08-01); D-11 outcome retire (08-03)
provides:
  - Race pairs 5a to 5d, 5h, 5i and 7 on the plan 02 harness
  - Races 5e to 5g for requests naming a user whose deletion commits
  - ForeignKeyViolation to 404 'No user named' in FriendRequestService.send, UserBanService.ban, RoomInvitationService.invite
affects: [08-06, 08-10]

actuals:
  tokens: 14000
  tasks: 3
  commits: 4
plan_head_before: 83711c5553dd5ceeb7d2de72dd10c5f1b8645328
plan_head_after: de05554bc2520d328833416b89d57157f16faaeb

tech-stack:
  added: []
  patterns:
    - "A service maps ForeignKeyViolation on a user that vanished mid-request to the 404 get_by_username gives"
    - "Race fixture and Actor type live in the races conftest, shared by every race module"

key-files:
  created:
    - backend/tests/test_services/test_races/test_account_races.py
  modified:
    - backend/tests/test_services/test_races/conftest.py
    - backend/tests/test_services/test_races/test_room_races.py
    - backend/app/services/friend_request.py
    - backend/app/services/user_ban.py
    - backend/app/services/room_invitation.py

key-decisions:
  - "D-11 outcome: retire, so pair 7 asserts an immediate 409 from pk_usernames with no lock wait"
  - "Race tests patch app.services.user.verify_password to True instead of creating users with real hashes"

requirements-completed:
  - PERF-05
  - AUTH-10

coverage:
  - id: D1
    description: "Deletion racing a join, the owner's invitation and the owner's in-flight send ends in 404 or success, never 500 or deadlock; no member is left in a deleted room"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_account_races.py#5a to 5d"
        status: pass
    human_judgment: false
  - id: D2
    description: "A room created after the first lock pass restarts the deletion; a cascade deadlock aborts the deletion and it restarts, leaving the message authorless"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_account_races.py#5h, 5i"
        status: pass
    human_judgment: false
  - id: D3
    description: "A registration of a name whose deletion is uncommitted is refused at once and again after the commit"
    requirement: AUTH-10
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_account_races.py#test_registering_a_name_under_deletion_is_refused_at_once_and_stays_retired"
        status: pass
    human_judgment: false
  - id: D4
    description: "A friend request, user ban or invitation naming a user whose deletion commits answers 404 and writes nothing"
    requirement: PERF-05
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_account_races.py#5e to 5g"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-29
status: complete
---

# Phase 8 Plan 05: Account deletion races Summary

**Ten race tests prove account deletion against joins, invitations, the owner's send, a same-name registration and other users' requests, plus a ForeignKeyViolation to 404 mapping in three services.**

## Performance

- **Duration:** 6 min
- **Tasks:** 3
- **Files modified:** 6

## Accomplishments
- 5a to 5d, 5h, 5i: deletion never waits on the owner's send while holding the users row, restarts when a room appears mid-deletion, and restarts after a Postgres deadlock abort.
- Pair 7 (retire): the registry row refuses the name at once, with no lock wait, before and after the deletion commits.
- 5e to 5g: a request naming alice while her deletion commits answers 404 'No user named "alice"' and writes no row; before, it was a 500.

## Task Commits

1. **Task 1: pair 5** - `5cf52a6` (test)
2. **Task 2: pair 7** - `563419b` (test)
3. **Task 3: requests naming a deleted user** - `896dc75` (test, RED), `de05554` (feat, GREEN)

## K020 mutations (each reverted)

| Test | Mutation | Assertion that failed |
|------|----------|-----------------------|
| 5a | join_room reads the room without get_for_update | B got IntegrityError (ForeignKeyViolation chat_members_chat_id_fkey) instead of 404 |
| 5b | drop with_for_update from lock_owned | revoke_membership calls lack (bob, R, deleted) |
| 5c | invite reads the room without get_for_update | B got IntegrityError (ForeignKeyViolation room_invitations_chat_id_fkey) instead of 404 |
| 5d | user row locked before the first lock_owned pass | send waits after its release (wait_for_lock True, expected False) |
| 5h | owned_chat_ids re-read replaced by a second lock_owned | send waits on the users row after its release |
| 5i | DeadlockDetected no longer retried | deletion returned OperationalError(DeadlockDetected) instead of None |
| 7 | registry insert uses on_conflict_do_nothing | B waits on uq_users_username (wait_for_lock True, expected False) |
| 5e | ForeignKeyViolation branch removed from friend_request send | IntegrityError ForeignKeyViolation friend_requests_recipient_id_fkey instead of 404 |
| 5f | branch removed from user_ban ban | IntegrityError ForeignKeyViolation user_bans_banned_id_fkey instead of 404 |
| 5g | branch removed from room_invitation invite | IntegrityError ForeignKeyViolation room_invitations_invitee_id_fkey instead of 404 |

## Files Created/Modified
- `backend/tests/test_services/test_races/test_account_races.py` - ten race tests
- `backend/tests/test_services/test_races/conftest.py` - `race` fixture, `Actor` type and `new_session` moved here from test_room_races.py
- `backend/tests/test_services/test_races/test_room_races.py` - imports them; `send_with` attachment_id optional
- `backend/app/services/friend_request.py`, `user_ban.py`, `room_invitation.py` - ForeignKeyViolation to 404

## Decisions Made
- D-11 outcome: retire (08-03 SUMMARY), so pair 7 is the immediate-409 test.
- verify_password is patched to True in the account race module (the plan allowed either choice).
- 5i and 5h run the deleting session on one pinned connection so its backend pid survives a restart rollback.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Shared race helpers moved to conftest**
- **Found during:** Task 1
- **Issue:** the new module needs the `race` fixture, `Actor` and `new_session` that lived in test_room_races.py; importing a fixture across test modules duplicates it.
- **Fix:** moved the three into the races conftest, imported the rest (`act`, `count`, `assert_refused`, `seed_room`, `seed_upload`, `send_with`) from test_room_races.
- **Files modified:** conftest.py, test_room_races.py
- **Commit:** 5cf52a6

**Total deviations:** 1 auto-fixed (1 blocking). **Impact:** none on behavior; the existing 9 race tests still pass.

## Issues Encountered
None.

## Known Stubs
None.

## Threat Flags
None.

## Next Phase Readiness
Races for AUTH-10 and PERF-05 are covered. The residual recorded in 08-01 (a request holding one of the user's child rows that Postgres picks as deadlock victim answers 500) stays accepted.

## Self-Check: PASSED
- test_account_races.py exists; commits 5cf52a6, 563419b, 896dc75, de05554 are ancestors of HEAD.
- `uv run pytest tests/test_services/test_races tests/test_api/test_friend_requests.py tests/test_api/test_user_bans.py tests/test_api/test_room_invitations.py`: 79 passed; ruff and mypy clean.
