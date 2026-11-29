---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 02
subsystem: api
tags: [fastapi, sqlalchemy, postgres, alembic, advisory-lock, policy]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: friend_requests table, FriendRequestService.send, friend_request_repository
provides:
  - friendships, user_bans and dm_pairs tables (migration 0011) with ordered-pair CHECKs and cascading user FKs
  - Friendship, UserBan and DmPair models
  - messaging_allowed_clause, the one SQL definition of friends with no ban either way
  - FriendshipRepository.lock_pair (pg_advisory_xact_lock on the ordered pair), exists_pair, messaging_allowed
  - UserBanRepository.exists_between and FriendRequestRepository.get_pair
  - policy.messaging_allowed, policy.banned_either_way, policy.has_banned
  - Send refusals 403 (ban either way, one text), 409 friends, 409 pending, 409 crossing request
affects: [07-03 accept, 07-04 chat list, 07-05 dialog post check, 07-07 user ban, 07-08 race proof, 07-09 presence audience]

actuals:
  tokens: 9500
  tasks: 2
  commits: 2
plan_head_before: d5fa24f5b0c3aa49045610e94d6e1be4056bf7b5
plan_head_after: ea1bb92876e66f15009f4ed15cc1a3f70355e6dd

tech-stack:
  added: []
  patterns:
    - "One module-level SQL clause (messaging_allowed_clause) reused by single and batched checks"
    - "Advisory transaction lock on the ordered pair taken in the route-facing service, not the write step"

key-files:
  created:
    - backend/migrations/versions/0011_create_friendships_and_user_bans.py
    - backend/app/models/friendship.py
    - backend/app/models/user_ban.py
    - backend/app/models/dm_pair.py
    - backend/app/repositories/friendship.py
    - backend/app/repositories/user_ban.py
    - backend/tests/test_repositories/test_friendship.py
  modified:
    - backend/app/models/models.py
    - backend/app/repositories/friend_request.py
    - backend/app/policy.py
    - backend/app/services/friend_request.py
    - backend/tests/test_policy.py
    - backend/tests/test_api/test_friend_requests.py

key-decisions:
  - "Lock and refusals live in FriendRequestService.send, not send_write_step, matching the join_write_step split"
  - "Ban refusal precedes friends and pending refusals; both ban directions share one 403 text"

patterns-established:
  - "Pair tables key on (user_low, user_high) with CHECK user_low < user_high; callers order with min/max or least/greatest"

requirements-completed: [FRND-02, FRND-04, FRND-06, FRND-09]

coverage:
  - id: D1
    description: "Pair tables with their invariants as database constraints, cascading with users and chats"
    requirement: FRND-09
    verification:
      - kind: integration
        ref: "backend/tests/test_repositories/test_friendship.py"
        status: pass
      - kind: integration
        ref: "backend/tests/test_migrations.py#test_migrations_match_models"
        status: pass
    human_judgment: false
  - id: D2
    description: "messaging_allowed is true only with a friendship and no ban in either direction; banned_either_way and has_banned read the ban rows"
    requirement: FRND-06
    verification:
      - kind: integration
        ref: "backend/tests/test_policy.py#test_a_ban_in_either_direction_stops_messaging_between_friends"
        status: pass
      - kind: integration
        ref: "backend/tests/test_policy.py#test_has_banned_reads_the_directed_row_only"
        status: pass
    human_judgment: false
  - id: D3
    description: "Send refused with 403 (same text for both ban directions), 409 friends, 409 pending and 409 crossing; nothing written; 404 and 422 come first"
    requirement: FRND-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_a_send_to_someone_you_banned_answers_the_same_403"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_a_crossing_request_is_refused_and_never_auto_accepts"
        status: pass
    human_judgment: false
  - id: D4
    description: "Sends on one pair take the advisory lock before reading pair state; the lock is one per pair in either argument order"
    requirement: FRND-04
    verification:
      - kind: integration
        ref: "backend/tests/test_repositories/test_friendship.py#test_lock_pair_holds_one_lock_per_pair_whatever_the_argument_order"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_a_send_takes_the_pair_lock_before_it_writes"
        status: pass
    human_judgment: false

duration: 5 min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 02: Pair Tables, Lock and Send Refusals Summary

**Friendships, directed user bans and dialog pairs with DB-enforced pair order, one SQL friends-and-no-ban clause behind three policy predicates, and an advisory pair lock with the full friend-request refusal list**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-28T23:56:30Z
- **Completed:** 2026-11-29T00:01:00Z
- **Tasks:** 2
- **Files modified:** 13

## Accomplishments
- Migration 0011 adds friendships, user_bans and dm_pairs; ordered-pair CHECKs, directed-ban self CHECK, unique dialog per chat, every user FK cascading
- `messaging_allowed_clause` is the single definition of "friends and no ban either way"; `policy.messaging_allowed` calls it
- `FriendRequestService.send` locks the ordered pair, then refuses ban (403, one text for both directions), friends (409), own pending (409) and crossing request (409) before any write; the IntegrityError mapping stays as backstop

## Task Commits

1. **Task 1: Pair tables with their invariants** - `cbe1f50` (feat)
2. **Task 2: Predicate, pair lock and send refusals** - `ea1bb92` (feat)

**Plan metadata:** committed with this SUMMARY (docs)

## Files Created/Modified
- `backend/migrations/versions/0011_create_friendships_and_user_bans.py` - three tables, constraints, indexes
- `backend/app/models/friendship.py`, `user_ban.py`, `dm_pair.py` - models matching the migration names
- `backend/app/repositories/friendship.py` - messaging_allowed_clause, lock_pair, exists_pair, messaging_allowed
- `backend/app/repositories/user_ban.py` - exists_between
- `backend/app/repositories/friend_request.py` - get_pair
- `backend/app/policy.py` - messaging_allowed, banned_either_way, has_banned
- `backend/app/services/friend_request.py` - lock and refusals in send
- `backend/tests/test_repositories/test_friendship.py`, `test_policy.py`, `test_api/test_friend_requests.py`

## Decisions Made
- Lock and refusals stay in `send`, keeping `send_write_step` free of policy, as Phase 6 does for `join_write_step`.

## Deviations from Plan

### Notes

**1. Both tdd="true" tasks were committed as one green commit each, not RED then GREEN**
- Tests and code were written together; falsifiability was proven by mutation (K020): dropping the ban check, the friends check, the pending-sender comparison, the lock call, the NOT EXISTS ban clause and the greatest() half of the friends clause each made a test fail, then each was restored.
- Impact: no RED commit in git history.

**2. [Rule 2 - Missing critical] Added two tests for the pair lock**
- **Found during:** Task 2
- **Issue:** Removing the lock call from `send` left every planned test green; the plan defers the race proof to plan 08.
- **Fix:** A repository test that a second connection cannot take the lock for the pair in either argument order, and an API test that `send` takes the lock before any write.
- **Files modified:** backend/tests/test_repositories/test_friendship.py, backend/tests/test_api/test_friend_requests.py
- **Commit:** ea1bb92

**Total deviations:** 1 auto-added test coverage, 1 process note.
**Impact on plan:** No scope creep; the actual two-connection race stays with plan 08.

## Issues Encountered
None. Full backend suite: 729 passed; ruff, ruff format and mypy clean; single alembic head.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 07-03 accept can reuse `lock_pair`, `exists_pair` and `get_pair`; plans 04, 05 and 09 reuse `messaging_allowed_clause`.

## Threat Flags
None - new surface is covered by T-07-06 to T-07-08.

## Known Stubs
None.

## Self-Check: PASSED
- Created files exist on disk; commits cbe1f50 and ea1bb92 are ancestors of HEAD.
