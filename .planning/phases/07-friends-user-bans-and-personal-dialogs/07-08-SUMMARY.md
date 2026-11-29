---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 08
subsystem: api
tags: [fastapi, websocket, user-ban, postgres-advisory-lock, concurrency-test]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: UserBanService.ban, friendship pair lock, accept write step, user_bans router
provides:
  - GET /api/v1/user-bans/ listing the caller's bans with the banned user
  - DELETE /api/v1/user-bans/{user_id} (204) removing only the ban
  - UserBanDeleted event ("user_ban.deleted", banned_id only) to the banner's sockets
  - two-connection accept-versus-ban race test that fails without the pair lock
affects: [frontend banned users list, phase 07 verification]

actuals:
  tokens: 5500
  tasks: 2
  commits: 2
plan_head_before: 5d81552459e427e2175bf1ab9206c9857b10ff0a
plan_head_after: 3940cf8f6ef1fff168788a8cc83d641dafcc85a9

tech-stack:
  added: []
  patterns:
    - "Concurrency test: two AsyncSession objects on the engine, one commit held at an asyncio.Event gate, the second task asserted still pending"

key-files:
  created:
    - backend/tests/test_services/test_pair_lock.py
  modified:
    - backend/app/repositories/user_ban.py
    - backend/app/schemas/user_ban.py
    - backend/app/schemas/events.py
    - backend/app/services/user_ban.py
    - backend/app/api/v1/endpoints/user_bans.py
    - backend/tests/test_api/test_user_bans.py
    - backend/tests/test_openapi.py

key-decisions:
  - "Unbanning a user who is not banned answers 404 'This user is not banned'; no pair lock and no event to the formerly banned user"
  - "The bans list is unpaged and unordered; the test compares it without relying on order"
  - "The race test sessions come from the engine (own pooled connection each) instead of binding to hand-opened connections"

requirements-completed: [FRND-08, FRND-06, FRND-04]

coverage:
  - id: D1
    description: "A banner lists the users they banned; a banned user's list is empty"
    requirement: FRND-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_user_bans.py#test_the_banner_lists_their_bans_and_the_banned_user_sees_none"
        status: pass
    human_judgment: false
  - id: D2
    description: "Lifting a ban deletes only the ban, tells only the banner, keeps the dialog read-only until a new request is accepted, and answers 404 for a missing or foreign ban"
    requirement: FRND-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_user_bans.py#test_lifting_a_ban_tells_only_the_banner_and_removes_only_the_ban"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_user_bans.py#test_lifting_a_ban_keeps_the_dialog_read_only_until_a_new_request_is_accepted"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_user_bans.py#test_lifting_a_ban_that_is_not_there_answers_404_and_the_banned_user_cannot_lift_it"
        status: pass
    human_judgment: false
  - id: D3
    description: "Concurrent accept and ban of one pair cannot leave a friendship beside a ban"
    requirement: FRND-06
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_pair_lock.py#test_accept_and_ban_of_one_pair_never_leave_a_friendship_beside_the_ban"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 08: Ban list, unban and pair-lock race proof Summary

**GET and DELETE on /api/v1/user-bans/ list and lift a user's own bans (lifting never restores the friendship), plus a two-connection test proving the pair advisory lock keeps accept and ban from leaving a friendship beside a ban.**

## Performance

- **Duration:** about 4 min
- **Completed:** 2026-11-29T00:27:34Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- Banner lists their bans (unpaged, each with the banned user's id and username) and lifts one with 204; `user_ban.deleted` carries only `banned_id` and reaches only the banner's sockets.
- Dialog stays read-only after an unban and turns writable again after a new request is accepted (D-36).
- Race test: accept holds its commit at a gate, a concurrent ban of the same pair stays pending for 0.3 s, then both finish with one ban, no friendship and a read-only dialog.

## Task Commits

1. **Task 1: banner lists their bans and lifts one** - `33e96d3` (feat)
2. **Task 2: two connections prove the pair lock** - `3940cf8` (test)

**Plan metadata:** docs commit following this summary.

## K020 mutation proof (Task 2)

- `lock_pair` removed from `UserBanService.ban`: test fails, `assert (1, 1) == (1, 0)` (friendship beside the ban).
- `lock_pair` removed from `FriendRequestService.accept`: test fails, `assert (1, 1) == (1, 0)`.
- Both restored: test passes. `git diff` shows no production change from the experiment.

## Verification

- `pytest` full backend suite: 799 passed.
- `ruff check`, `ruff format --check` and `mypy app`: clean.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None

## Known Stubs

None

## Threat Flags

None

## Next Phase Readiness
Backend for bans is complete (create, list, lift). Frontend entry points for the Banned users list remain for later plans.

## Self-Check: PASSED
- FOUND: backend/tests/test_services/test_pair_lock.py
- FOUND commits 33e96d3 and 3940cf8 (ancestors of HEAD)
