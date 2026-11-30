---
phase: 06-private-rooms-and-moderation
plan: 04
subsystem: api
tags: [fastapi, moderation, bans, pagination]

requires:
  - phase: 06-private-rooms-and-moderation
    provides: RoomModerationService, room lock, is_room_admin and the room_bans writes from plans 01 and 03
provides:
  - GET /api/v1/rooms/{chat_id}/bans answering PaginatedResponse[RoomBan] with user and banned_by_user resolved in one query
  - DELETE /api/v1/rooms/{chat_id}/bans/{user_id} answering 204
  - RoomBan.user and RoomBan.banned_by_user relationships and the RoomBan read schema
  - RoomBanRepository.list_by_room and count_by_room
affects: [06-09, 06-12, phase-08]

actuals:
  tokens: 9000
  tasks: 2
  commits: 4
plan_head_before: fe27ff9938f03bb23164281e8b4af46a0a382b55
plan_head_after: 360867e461dbf4906a9e6c287bcf51f147edbbcc

tech-stack:
  added: []
  patterns:
    - "Offset list of a moderation resource copies the catalog envelope; related users come from joinedload at the query site (K032)"
    - "A membership write takes the rooms row lock first, then the policy check, then one commit"

key-files:
  created:
    - backend/app/schemas/room_ban.py
    - backend/tests/test_api/test_room_bans.py
  modified:
    - backend/app/models/room_ban.py
    - backend/app/repositories/room_ban.py
    - backend/app/services/room_moderation.py
    - backend/app/api/v1/endpoints/rooms.py

key-decisions:
  - "Unban with no ban row answers 404 \"This user is not banned from this room\" (not in D-03)"
  - "list_bans reads the room without a lock; unban takes the room lock like every other membership write"
  - "Unban publishes no hub event: the banned user holds no subscription and the list is fetched on demand"

patterns-established:
  - "Ban list order is created_at then user_id, so equal timestamps are stable"

requirements-completed: [MOD-07, MOD-08, MOD-05]

coverage:
  - id: D1
    description: "Admins list a room's bans with user, banner, banner null after the banner is deleted, time, oldest first, in bounded pages"
    requirement: MOD-07
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_bans.py"
        status: pass
    human_judgment: false
  - id: D2
    description: "Any admin unbans a user: only that room's ban row goes, no frame, public rejoin 201, private room still needs an invitation"
    requirement: MOD-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_bans.py#test_an_admin_unbans_at_once_with_no_frame_and_the_user_rejoins_a_public_room"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_bans.py#test_after_an_unban_a_private_room_still_needs_an_invitation"
        status: pass
    human_judgment: false
  - id: D3
    description: "A removed member stays banned until the unban route runs"
    requirement: MOD-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_moderation.py"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_bans.py"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 04: Ban list and unban Summary

**Paged, oldest-first ban list with user and banner resolved by joinedload, and a room-locked admin unban that deletes only the ban row.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T16:18:00Z
- **Completed:** 2026-11-28T16:21:15Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- GET /rooms/{chat_id}/bans lists bans by `created_at, user_id` with `user` and `banned_by_user` in one query plus one count; a deleted banner gives null for both banner fields.
- DELETE /rooms/{chat_id}/bans/{user_id} locks the room, checks admin, deletes the one row, commits, sends no frame.
- Full backend suite 466 passed; ruff, ruff format and mypy clean; `alembic check` test stays green (relationships only, no table change).

## Task Commits

1. **Task 1: The ban list with banner and time, oldest first, in pages**
   - RED `252d816` (test), GREEN `5881d78` (feat)
2. **Task 2: Unban deletes only the ban row**
   - RED `fe415e9` (test), GREEN `360867e` (feat)

**Plan metadata:** docs commit follows (SUMMARY, STATE, ROADMAP, REQUIREMENTS)

## Files Created/Modified
- `backend/app/models/room_ban.py` - user and banned_by_user relationships
- `backend/app/schemas/room_ban.py` - RoomBan read schema
- `backend/app/repositories/room_ban.py` - list_by_room, count_by_room
- `backend/app/services/room_moderation.py` - list_bans, unban
- `backend/app/api/v1/endpoints/rooms.py` - the two routes
- `backend/tests/test_api/test_room_bans.py` - order, tie-break, null banner, paging, empty, 403/404/422, unban flows

## Decisions Made
See key-decisions. Edge MOD-08 concurrency stays a backstop: the rooms row lock orders unban and join, Phase 8 proves it with two connections.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Next Phase Readiness
Plan 09 can render the Banned users tab from the list and unban routes. Plan 12 still adds the ban list to scripts/explain_plans.py.

## Self-Check: PASSED
FOUND backend/app/schemas/room_ban.py
FOUND backend/tests/test_api/test_room_bans.py
FOUND 252d816
FOUND 5881d78
FOUND fe415e9
FOUND 360867e

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
