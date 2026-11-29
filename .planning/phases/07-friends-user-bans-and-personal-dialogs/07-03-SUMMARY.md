---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 03
subsystem: api
tags: [fastapi, sqlalchemy, websocket, friends, dialogs]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: friendships and dm_pairs tables, pair lock, policy.banned_either_way, publish_request_deleted
provides:
  - POST /api/v1/friend-requests/{id}/accept (204) claiming the request and writing friendship plus dialog
  - FriendRequestService.accept_write_step(db, sender, recipient), callable inside another transaction
  - DmPairRepository, FriendRequestRepository.get_loaded and claim
  - FriendshipCreated event with the partner and published presence status
  - befriend test helper for later plans
affects: [07-04 chat list, 07-05 dialog read-only rules, 07-08 race proof, Phase 8 seed]

actuals:
  tokens: 12500
  tasks: 2
  commits: 2
plan_head_before: d12067fe776340c1807d940eba9a4bb1802d557b
plan_head_after: 7b958fd

tech-stack:
  added: []
  patterns:
    - "Write step returns after-commit work; wrapper commits once and runs it with the request deletion publish"

key-files:
  created:
    - backend/app/repositories/dm_pair.py
    - backend/app/schemas/friendship.py
    - backend/tests/test_api/test_dialogs.py
  modified:
    - backend/app/repositories/friend_request.py
    - backend/app/schemas/events.py
    - backend/app/services/friend_request.py
    - backend/app/api/v1/endpoints/friend_requests.py
    - backend/tests/test_api/test_friend_requests.py
    - backend/tests/test_services/test_friend_request.py
    - backend/tests/test_openapi.py

key-decisions:
  - "Accept answers 204; every tab learns the friendship from friendship.created"
  - "Ban check runs before the claim, so a refused accept writes nothing"
  - "A dialog is created only inside accept_write_step and reused by the pair key"

requirements-completed: [FRND-04, FRND-01, MSG-02]

coverage:
  - id: D1
    description: "Recipient accepts: friendship, dm chat, two member rows; sender, stranger, repeat and unknown id get 404"
    requirement: FRND-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_the_recipient_accepts_and_both_users_get_the_friendship_and_the_dialog"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_accept_by_anyone_but_the_recipient_or_twice_or_unknown_answers_404"
        status: pass
    human_judgment: false
  - id: D2
    description: "Both sockets are subscribed to the dialog and receive friend_request.deleted and friendship.created with partner status"
    requirement: FRND-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_the_recipient_accepts_and_both_users_get_the_friendship_and_the_dialog"
        status: pass
    human_judgment: false
  - id: D3
    description: "Re-friending reuses the dialog with history and members; accept under a ban answers 403 and writes nothing"
    requirement: FRND-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_befriending_again_reuses_the_dialog_with_its_history_and_members"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_accept_under_a_ban_answers_403_and_writes_nothing"
        status: pass
    human_judgment: false
  - id: D4
    description: "Dialog works through the room message, history and member routes with no admin delete"
    requirement: MSG-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_dialogs.py"
        status: pass
    human_judgment: false
  - id: D5
    description: "accept_write_step never commits"
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_friend_request.py#test_accept_write_step_leaves_the_commit_to_its_caller"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 03: Accept a friend request into a friendship and dialog Summary

**Accept claims the request under the pair lock, writes the friendship, creates or reuses the pair's dm chat, subscribes both users' sockets and publishes friendship.created with the partner's live presence.**

## Performance

- **Duration:** 4 min
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- accept route with 404 for sender, stranger, repeat and unknown id; 403 under a ban before any write
- accept_write_step flushes only and returns its after-commit work for Phase 8 reuse
- dialog reused on re-friending with the same chat, history and two members
- dialog messages, history and members served by the shared chat routes, partner message delete refused

## Task Commits

1. **Task 1: Accept writes the friendship, opens the dialog and tells both users** - `f33283b` (feat)
2. **Task 2: Dialog reuse, room-like behaviour, write step never commits** - `7b958fd` (test)

## Files Created/Modified
- `backend/app/services/friend_request.py` - accept and accept_write_step
- `backend/app/repositories/friend_request.py` - get_loaded, claim
- `backend/app/repositories/dm_pair.py` - DmPairRepository
- `backend/app/schemas/friendship.py` - FriendshipPartner, Friendship
- `backend/app/schemas/events.py` - FriendshipCreated in ServerEvent
- `backend/app/api/v1/endpoints/friend_requests.py` - accept route
- `backend/tests/test_api/test_dialogs.py` - dialog behaviour tests

## Decisions Made
Followed plan: 204 on accept, ban check before the claim, dialog created only through accept.

## Deviations from Plan

The re-friend and ban-defence tests for Task 2 live in test_friend_requests.py, which Task 1 also edits, so they landed in the Task 1 commit. No production change was needed for Task 2.

**Total deviations:** 0 auto-fixed
**Impact on plan:** none.

## Issues Encountered
None. Mutation checks: forcing a new chat on every accept fails the re-friend test; disabling the ban check fails the ban test. Full backend suite 739 passed, ruff and mypy clean.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Ready for 07-04 (chat list carries the friendship); befriend helper available.

## Self-Check: PASSED

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
