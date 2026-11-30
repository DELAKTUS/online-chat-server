---
phase: 06-private-rooms-and-moderation
plan: 07
subsystem: api
tags: [fastapi, rooms, websocket, cascade-delete, transactions]

requires:
  - phase: 06-private-rooms-and-moderation
    provides: room invitations, revoke_membership with causes, AfterCommit write steps from plans 01 to 06
provides:
  - PUT /api/v1/rooms/{chat_id} saving name, description and visibility together for the owner, with room.updated to chat:{id}
  - invitations dropped in the same transaction when a private room becomes public, invitation.deleted to each invitee
  - DELETE /api/v1/rooms/{chat_id} removing every row of the room with one Core DELETE that relies on the cascades
  - RoomService.delete_write_step, a no-commit step Phase 8 account deletion reuses per owned room
  - hub rule - no member.left for MembershipCause.deleted
affects: [06-10, 06-11, 06-13, phase-08, phase-09]

actuals:
  tokens: 8300
  tasks: 2
  commits: 4
plan_head_before: 6d93eb28bc8f8367f180440e73aa848c6fd26ce1
plan_head_after: 273e0e628e09f46bd7d8680f1fb11196fa2ec2b4

tech-stack:
  added: []
  patterns:
    - "A destructive write step reads ids in separate statements, deletes, and returns an AfterCommit closure; its caller owns the lock and the commit"
    - "Room delete is one Core DELETE on chats so the database cascades do the work and no ORM child loading happens"

key-files:
  created:
    - backend/tests/test_api/test_room_settings.py
    - backend/tests/test_api/test_room_delete.py
    - backend/tests/test_services/test_room.py
  modified:
    - backend/app/schemas/room.py
    - backend/app/schemas/events.py
    - backend/app/policy.py
    - backend/app/repositories/room_invitation.py
    - backend/app/repositories/chat.py
    - backend/app/repositories/chat_member.py
    - backend/app/services/room.py
    - backend/app/api/v1/endpoints/rooms.py
    - backend/app/realtime/hub.py
    - backend/tests/test_openapi.py
    - backend/tests/test_realtime/test_hub.py

key-decisions:
  - "Settings is a PUT with all three fields required, so RoomUpdate redeclares description and visibility without defaults"
  - "delete_write_step does not lock: delete_room locks the rooms row and Phase 8 locks in chat_id order"
  - "No member.left per member for a deleted room, so a 1000-member room sends each socket one frame"

patterns-established:
  - "Owner-only room actions ask policy.can_manage_room on the locked room row"

requirements-completed: [ROOM-08, ROOM-09, ROOM-05]

coverage:
  - id: D1
    description: "Owner saves name, description and visibility in one request; name lowercased; taken name 409; non-owner 403; room.updated reaches every member after the commit"
    requirement: ROOM-09
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_settings.py (18 tests)"
        status: pass
    human_judgment: false
  - id: D2
    description: "A room made private keeps its members and leaves the catalog; a private room made public loses its pending invitations and the invitees are told"
    requirement: ROOM-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_settings.py#test_switching_to_public_deletes_pending_invitations_and_tells_the_invitees"
        status: pass
    human_judgment: false
  - id: D3
    description: "Owner deletes a room: one transaction removes chats, rooms, members, messages, bans and invitations; every member gets membership.revoked with cause deleted and no member.left; invitees get invitation.deleted"
    requirement: ROOM-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_delete.py#test_delete_removes_every_row_and_tells_members_and_invitees"
        status: pass
      - kind: unit
        ref: "backend/tests/test_realtime/test_hub.py#test_revoke_membership_for_a_deleted_room_sends_no_member_left"
        status: pass
    human_judgment: false
  - id: D4
    description: "delete_write_step never commits, proven by a spy and a rollback that finds every row again"
    requirement: ROOM-08
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_room.py#test_delete_write_step_leaves_the_commit_to_its_caller"
        status: pass
    human_judgment: false

duration: 5min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 7: Room Settings and Deletion Summary

**Owner-only room settings (PUT, room.updated, invitations dropped on switch to public) and room deletion by one cascading Core DELETE in a no-commit step Phase 8 reuses.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-28T16:40:06Z
- **Completed:** 2026-11-28T16:45:00Z
- **Tasks:** 2
- **Files modified:** 14

## Accomplishments
- PUT /api/v1/rooms/{chat_id} replaces name, description and visibility with the Phase 2 validators; 409 on a taken name, 403 for admins and members, 404 for a missing room or a dm chat.
- room.updated is published to chat:{id} only after the commit; no notice or message row is written.
- Switching private to public deletes pending invitations in the same transaction and sends invitation.deleted to each invitee.
- DELETE /api/v1/rooms/{chat_id} answers 204; one DELETE on chats removes the room, members, messages, bans and invitations through the cascades.
- Every member (owner included) gets membership.revoked with cause deleted and is unsubscribed; the hub sends no member.left for a deleted room.
- delete_write_step never commits; a spy plus rollback test fails if it does (a mutant that commits fails the test).

## Task Commits

1. **Task 1: owner-only settings** - `507fb25` (test), `907ea3c` (feat)
2. **Task 2: room deletion** - `e3ac8ef` (test), `273e0e6` (feat)

**Plan metadata:** docs commit follows this file.

## Files Created/Modified
- `backend/app/services/room.py` - update_settings, delete_write_step, delete_room
- `backend/app/schemas/room.py` - RoomUpdate
- `backend/app/schemas/events.py` - RoomUpdated in ServerEvent
- `backend/app/policy.py` - can_manage_room
- `backend/app/repositories/room_invitation.py` - delete_for_room (DELETE ... RETURNING invitee_id)
- `backend/app/repositories/chat.py` - delete_chat
- `backend/app/repositories/chat_member.py` - user_ids
- `backend/app/realtime/hub.py` - no member.left for cause deleted
- `backend/app/api/v1/endpoints/rooms.py` - PUT and DELETE routes
- `backend/tests/test_api/test_room_settings.py`, `test_room_delete.py`, `backend/tests/test_services/test_room.py`, `test_realtime/test_hub.py`, `test_openapi.py` - tests

## Decisions Made
- PUT with required fields instead of the rule file's all-optional Update, because the three settings save together (D-31).
- The delete step takes no lock and no policy; delete_room owns both, Phase 8 will lock in chat_id order.
- Files and images are not touched here; plan 13 adds the blob unlink to the same step.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. The ROOM-08 concurrency edge (send racing the delete, join racing it) is a backstop for Phase 8 two-connection tests, as the plan states.

## Known Stubs
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plans 10 and 11 can render the settings dialog and handle room.updated and cause deleted.
- Plan 13 adds the file and image unlink to delete_write_step's returned work.
- Full backend suite: 525 passed; ruff and mypy clean.

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*

## Self-Check: PASSED

- Created files exist: test_room_settings.py, test_room_delete.py, test_services/test_room.py
- Commits 507fb25, 907ea3c, e3ac8ef, 273e0e6 are ancestors of HEAD
