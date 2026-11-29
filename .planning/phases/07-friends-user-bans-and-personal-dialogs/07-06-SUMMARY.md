---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 06
subsystem: api
tags: [fastapi, friendship, websocket, invitations, pytest]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: pair lock and accept_write_step (07-03), policy.has_banned (07-02), read-only dialog refusal (07-05)
provides:
  - DELETE /api/v1/friends/{user_id} answering 204, or 404 for a non-friend
  - FriendshipService.remove_write_step (flush only) and remove, announce_friendship_ended
  - friendship.deleted event with chat_id and partner_id, published to both users
  - Room invitations refuse in the direction D-29 sets (banned cannot invite banner, banner cannot accept from banned)
affects: [07-07 user bans, 07-09 presence step, 07-13 frontend friends list]

actuals:
  tokens: 4245
  tasks: 2
  commits: 2
plan_head_before: 6decef95a04a34b778c896ebd20782c295f5dbb3
plan_head_after: 6db1d108d9e1dd4b2b2d98546ae2bb15190886ae

tech-stack:
  added: []
  patterns:
    - "Write step returns after-commit work or None; the wrapper locks, commits and runs the work"
    - "announce_friendship_ended is the one publisher of friendship.deleted, shared with the ban"

key-files:
  created:
    - backend/app/services/friendship.py
    - backend/app/api/v1/endpoints/friends.py
    - backend/tests/test_api/test_friends.py
    - backend/tests/test_services/test_friendship.py
  modified:
    - backend/app/repositories/friendship.py
    - backend/app/schemas/friendship.py
    - backend/app/schemas/events.py
    - backend/app/api/v1/api.py
    - backend/app/services/room_invitation.py
    - backend/tests/test_openapi.py
    - backend/tests/test_api/test_room_invitations.py

key-decisions:
  - "Removing a non-friend, yourself included, answers 404 This user is not your friend"
  - "The banner accepting an invitation from the banned user answers 403 You cannot accept this invitation"
  - "Dialog rows, memberships and hub subscriptions are untouched on removal; read-only is derived by policy"

requirements-completed: [FRND-05, FRND-07, FRND-06]

coverage:
  - id: D1
    description: "A friend is removed in one request; both users' sockets receive friendship.deleted with ids only; the dialog keeps its history and becomes read-only for both"
    requirement: FRND-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friends.py#test_removing_a_friend_freezes_the_dialog_and_both_sockets_hear_only_the_ids"
        status: pass
      - kind: unit
        ref: "backend/tests/test_services/test_friendship.py#test_remove_write_step_leaves_the_commit_to_its_caller"
        status: pass
    human_judgment: false
  - id: D2
    description: "A user ban blocks invitations from the banned user and acceptance by the banner, while the banner may still invite the banned user"
    requirement: FRND-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_a_banned_user_cannot_invite_the_banner"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_the_banner_cannot_accept_an_invitation_from_the_banned_user"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_the_banner_may_invite_the_banned_user_and_they_may_accept"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 06: Remove friend and invitation ban checks Summary

**DELETE /api/v1/friends/{user_id} removes a friendship under the pair lock, freezes the dialog read-only for both users with a single friendship.deleted event, and room invitations obey a user ban in exactly the D-29 direction.**

## Performance

- **Duration:** 3 min
- **Completed:** 2026-11-29
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments
- `FriendshipRepository.delete_pair`, `FriendshipRef` and `FriendshipDeleted` (in the ServerEvent union and OpenAPI test)
- `FriendshipService.remove_write_step` flushes only; `announce_friendship_ended` is the single publisher, ready for the ban in plan 07
- `DELETE /api/v1/friends/{user_id}` registered under `/friends`
- `RoomInvitationService.invite` and `accept` call `policy.has_banned` in the one direction D-29 sets

## Task Commits

1. **Task 1: Remove friend ends the friendship and freezes the dialog** - `13b391f` (feat)
2. **Task 2: A user ban blocks room invitations in one direction** - `6db1d10` (feat)

## Decisions Made
See key-decisions. Mutation checks (K020): swapping the has_banned arguments fails two invitation tests; adding a commit to the write step fails the spy test.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. Full backend suite: 783 passed; ruff and mypy clean.

## Next Phase Readiness
Plan 07 can reuse `announce_friendship_ended` and `friendship_repository.delete_pair` for the ban; the invitation accept refusal guards only an invite that raced the ban.

## Self-Check: PASSED
