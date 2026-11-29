---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 07
subsystem: api
tags: [fastapi, websocket, user-ban, friendship, postgres-advisory-lock]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: friendship pair lock, delete_pair, dm_pair, announce_friendship_ended, publish_request_deleted, publish_deleted
provides:
  - POST /api/v1/user-bans/ banning by username
  - UserBanService.ban and ban_write_step (flush only, returns after-commit work)
  - UserBanCreated event ("user_ban.created") to the banner only
  - FriendRequestRepository.delete_pair and RoomInvitationRepository.delete_from_inviter
affects: [07-08, user ban list and unban, ban-versus-accept race test, frontend ban entry points]

actuals:
  tokens: 15000
  tasks: 2
  commits: 2
plan_head_before: e8e89a8ed27eab559d9a716e6bdac045c040bdda
plan_head_after: 3a5bcb30364b1291dcb82e9acd8e5dce9ec0417b

tech-stack:
  added: []
  patterns:
    - "Write step flushes and returns after-commit work; the caller commits once and maps pk_user_bans IntegrityError to 409"
    - "Each delete is a separate ordered statement inside the one transaction (K023)"

key-files:
  created:
    - backend/app/schemas/user_ban.py
    - backend/app/services/user_ban.py
    - backend/app/api/v1/endpoints/user_bans.py
    - backend/tests/test_api/test_user_bans.py
    - backend/tests/test_services/test_user_ban.py
  modified:
    - backend/app/schemas/events.py
    - backend/app/api/v1/api.py
    - backend/app/repositories/friend_request.py
    - backend/app/repositories/room_invitation.py
    - backend/tests/test_openapi.py

key-decisions:
  - "user_ban.created is published to user:{banner_id} only; the banned user hears only friendship.deleted and friend_request.deleted (D-30)"
  - "A ban does not touch rooms (D-27); shared membership and posting are asserted after the ban"

requirements-completed: [FRND-06, FRND-07, FRND-09]

duration: 4min
completed: 2026-11-29
status: complete
---

# Phase 07 Plan 07: User Ban Summary

**One route bans a user by username: the friendship, the pending request between the pair and the banned user's room invitations are deleted in one locked transaction, the dialog freezes for both, and only the banner is told about the ban.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-29T00:20:00Z
- **Completed:** 2026-11-29T00:24:00Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- POST /api/v1/user-bans/ answers 201 with banned_id, banned and created_at; 422 for self, 404 for an unknown name, 409 for a repeat ban
- Ban transaction under the pair lock: ban row, friendship, pending request (either direction), invitations from the banned user to the banner, each an ordered statement
- Events after commit: user_ban.created to the banner, friendship.deleted to both, friend_request.deleted to both, invitation.deleted to the banner
- Shared rooms left alone; dialog stays visible and read-only for both

## Task Commits

1. **Task 1: Ban ends the friendship and tells only the banner** - `baf7c52` (feat)
2. **Task 2: The ban removes pending requests and the banned user's invitations** - `3a5bcb3` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `backend/app/schemas/user_ban.py` - UserBanCreate and UserBan wire shapes
- `backend/app/services/user_ban.py` - UserBanService with ban_write_step and ban
- `backend/app/api/v1/endpoints/user_bans.py` - ban route with the self-ban 422
- `backend/app/schemas/events.py` - UserBanCreated in ServerEvent
- `backend/app/repositories/friend_request.py` - delete_pair returning the request id
- `backend/app/repositories/room_invitation.py` - delete_from_inviter returning chat ids
- `backend/tests/test_api/test_user_bans.py`, `backend/tests/test_services/test_user_ban.py` - HTTP, socket and write-step tests

## Decisions Made
- Followed the plan as specified. Mutation check: widening delete_from_inviter to both directions fails the invitation test.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Known Stubs
None

## Threat Flags
None - the new route is covered by the plan's threat model (T-07-23 to T-07-26).

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Plan 07-08 can add ban list, unban and the accept-versus-ban race test on the same pair lock. Full backend suite: 794 passed; ruff and mypy clean.

## Self-Check: PASSED

All created files exist; commits baf7c52 and 3a5bcb3 are on HEAD; task acceptance greps pass.

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
