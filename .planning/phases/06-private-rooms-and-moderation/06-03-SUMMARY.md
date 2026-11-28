---
phase: 06-private-rooms-and-moderation
plan: 03
subsystem: api
tags: [fastapi, websocket, roles, moderation, policy]

requires:
  - phase: 06-private-rooms-and-moderation
    provides: RoomModerationService.remove_member, room lock and removal matrix from plan 01; fk_rooms_owner_admin owner pin from plan 02
provides:
  - PATCH /api/v1/rooms/{chat_id}/members/{user_id} answering the full Member row
  - RoleUpdate schema and MemberUpdated server event in the ServerEvent union
  - policy.demotion_refusal and the room-admin branch of policy.can_delete_message
  - RoomModerationService.change_role and the shared _locked_target prelude
affects: [06-05, 06-08, 06-11, phase-08]

actuals:
  tokens: 7400
  tasks: 2
  commits: 4
plan_head_before: f5e378f6b9c471324dbe721e8dd14cb4cb4fc387
plan_head_after: 1d6c7d05c502fa286fbf7bf8b335731285e4e070

tech-stack:
  added: []
  patterns:
    - "A service method locks the room row first, then reads actor, target user and membership through one shared private prelude"
    - "Admin deletion is author deletion plus one policy branch: same route, refusal text and event"

key-files:
  created:
    - backend/tests/test_api/test_room_roles.py
  modified:
    - backend/app/schemas/member.py
    - backend/app/schemas/events.py
    - backend/app/policy.py
    - backend/app/services/room_moderation.py
    - backend/app/api/v1/endpoints/rooms.py
    - backend/tests/conftest.py
    - backend/tests/test_api/test_room_moderation.py
    - backend/tests/test_api/test_messages.py
    - backend/tests/test_openapi.py
    - backend/tests/test_policy.py

key-decisions:
  - "Removing admin rights from a plain member answers 409 \"{username} is not an admin\" (D-03 does not list this case)"
  - "The role route answers the same full Member row that member.updated carries, so the dialog can patch its cache from either"
  - "The admin delete branch reuses is_room_admin; the owner needs no branch because the database pins the owner's row to admin"
  - "dave and dave_client moved from test_room_moderation.py to conftest.py so two test modules share them without ruff F811"

patterns-established:
  - "Refusal order in change_role: room 404, actor admin 403, user 404, membership 404, then 409 already admin, or owner and self 403 before 409 not admin"

requirements-completed: [MOD-02, MOD-03, MOD-04, MOD-01]

coverage:
  - id: D1
    description: "Admins make and remove admin rights over PATCH with the full D-01 refusal matrix and no confirmation step"
    requirement: MOD-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_roles.py"
        status: pass
    human_judgment: false
  - id: D2
    description: "member.updated with the full member row reaches every socket on chat:{id} after the commit"
    requirement: MOD-03
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_roles.py#test_the_owner_makes_a_member_admin_and_every_socket_of_the_room_learns_it"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_roles.py#test_the_role_change_is_published_only_after_the_commit"
        status: pass
    human_judgment: false
  - id: D3
    description: "The owner never loses admin rights and an admin never removes their own"
    requirement: MOD-01
    verification:
      - kind: unit
        ref: "backend/tests/test_policy.py#test_demotion_refusal_protects_the_owner_and_the_actor"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_roles.py#test_the_owner_never_loses_admin_rights_and_an_admin_never_removes_their_own"
        status: pass
    human_judgment: false
  - id: D4
    description: "Room admins and the owner delete any message of their room through the one delete route; dialogs and plain members stay author-only"
    requirement: MOD-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_admins_delete_any_message_of_their_room_with_the_authors_delete_frame"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_in_a_dialog_a_member_cannot_delete_the_other_members_message"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 03: Admin roles and admin message deletion Summary

**PATCH member-role route with member.updated broadcast, owner and self protection in policy, and a room-admin branch on the single message delete policy.**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-28T16:11:30Z
- **Completed:** 2026-11-28T16:17:30Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments
- Admins grant and remove admin rights at once; the route answers the full member row and publishes member.updated after the commit.
- demotion_refusal keeps the owner and the acting admin from losing rights; fk_rooms_owner_admin stays the database backstop.
- remove_member and change_role share one lock-and-target prelude (_locked_target).
- can_delete_message gains the room-admin fallback; the message service, its 403 text and the message.deleted frame are unchanged. Dialogs stay author-only because room_role filters on kind room.
- Mutations checked: dropping the self check, swapping the two 409 checks and publishing before commit each fail the new tests.

## Task Commits

1. **Task 1: Make admin and Remove admin with member.updated**
   - RED `0e4d3cf` (test), GREEN `537bf09` (feat)
2. **Task 2: Admins delete any message of their room**
   - RED `f6e7e36` (test), GREEN `1d6c7d0` (feat)

**Plan metadata:** docs commit follows (SUMMARY, STATE, ROADMAP, REQUIREMENTS)

## Files Created/Modified
- `backend/app/services/room_moderation.py` - _locked_target, change_role
- `backend/app/policy.py` - demotion_refusal, admin branch of can_delete_message
- `backend/app/schemas/member.py` - RoleUpdate
- `backend/app/schemas/events.py` - MemberUpdated in the ServerEvent union
- `backend/app/api/v1/endpoints/rooms.py` - PATCH /{chat_id}/members/{user_id}
- `backend/tests/test_api/test_room_roles.py` - role matrix, sockets, idempotency, publish order
- `backend/tests/test_api/test_messages.py` - admin, dialog, null-author, repeat and demoted-admin deletes
- `backend/tests/test_policy.py`, `backend/tests/test_openapi.py` - policy and union cases
- `backend/tests/conftest.py`, `backend/tests/test_api/test_room_moderation.py` - dave fixtures moved to conftest

## Decisions Made
See key-decisions. Edge MOD-03 and MOD-04 concurrency stay backstops: the row locks order them, Phase 8 proves it with two connections.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Shared dave fixtures moved to conftest**
- **Found during:** Task 1 (test_room_roles.py)
- **Issue:** Importing the dave and dave_client fixtures from test_room_moderation.py makes ruff report F811 on every test that takes them as arguments, and a lint suppression is forbidden.
- **Fix:** Moved both fixtures unchanged into tests/conftest.py next to bob and carol; test_room_moderation.py keeps join_as, member_url and NOT_ADMIN_TEXT.
- **Files modified:** backend/tests/conftest.py, backend/tests/test_api/test_room_moderation.py
- **Verification:** full backend suite, 451 passed; ruff and mypy clean
- **Committed in:** 0e4d3cf

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Test-only relocation; no scope change.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Next Phase Readiness
Plans 08 and 11 can render member.updated and the admin delete. Role routes and the admin delete branch are covered by the full backend suite (451 passed).

## Self-Check: PASSED
FOUND backend/app/services/room_moderation.py
FOUND backend/tests/test_api/test_room_roles.py
FOUND 0e4d3cf
FOUND 537bf09
FOUND f6e7e36
FOUND 1d6c7d0

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
