---
phase: 06-private-rooms-and-moderation
plan: 01
subsystem: api
tags: [fastapi, websocket, moderation, postgres, sqlalchemy]

requires:
  - phase: 02-realtime-room-chat
    provides: hub, membership.revoked event, join and leave services, room_bans table
provides:
  - DELETE /api/v1/rooms/{chat_id}/members/{user_id}?cause=removed|banned (204)
  - RoomModerationService.remove_member (one function for ban and removal)
  - MembershipCause and the cause field of membership.revoked
  - policy.is_room_admin, policy.removal_refusal, ChatMemberRepository.room_role
affects: [06-02, 06-03, 06-04, 06-08, phase-08, phase-09]

actuals:
  tokens: 7755
  tasks: 2
  commits: 3
plan_head_before: de2bccf09ccfed58603c48b56ca98fec26ed84a4
plan_head_after: 1a50777e3f9afc7063f951333fe1f5b738492a53

tech-stack:
  added: []
  patterns:
    - "Room lock first: join, leave and remove_member all read the room with room_repository.get_for_update before anything else"
    - "Revocation unsubscribes open sockets synchronously, then publishes under hub.user_locks"

key-files:
  created:
    - backend/app/services/room_moderation.py
    - backend/tests/test_api/test_room_moderation.py
  modified:
    - backend/app/schemas/member.py
    - backend/app/schemas/events.py
    - backend/app/realtime/hub.py
    - backend/app/repositories/chat_member.py
    - backend/app/policy.py
    - backend/app/services/room.py
    - backend/app/api/v1/endpoints/rooms.py
    - backend/tests/conftest.py
    - backend/tests/test_policy.py
    - backend/tests/test_api/test_room_membership.py
    - backend/tests/test_realtime/test_hub.py
    - backend/tests/test_realtime/test_ws.py

key-decisions:
  - "Ban and Remove from room are one DELETE route and one service function that differ only in the cause query value; the cause is carried only in membership.revoked and is never stored"
  - "The owner is never a valid target: owner on own row gets the Phase 2 text, a non-owner admin on any admin row gets the ban-an-admin text"
  - "leave_room now takes the rooms row lock like join"

patterns-established:
  - "Admin check runs before any target lookup so a non-admin learns nothing about membership"

requirements-completed: [MOD-05, MOD-06, MOD-09, MOD-01]

duration: 4min
completed: 2026-11-28
status: complete

coverage:
  - id: D1
    description: "An admin bans or removes a member in one transaction; the target's sockets receive membership.revoked with the cause and stop receiving the room; REST access answers 403"
    requirement: MOD-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_moderation.py#test_ban_deletes_the_membership_writes_the_ban_and_cuts_bobs_sockets"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_moderation.py#test_removal_revokes_with_cause_removed_and_still_writes_a_ban"
        status: pass
    human_judgment: false
  - id: D2
    description: "Removal matrix and refusal texts (owner never targeted, only the owner bans an admin, non-admins refused before target lookup, idempotent second removal)"
    requirement: MOD-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_moderation.py"
        status: pass
      - kind: unit
        ref: "backend/tests/test_policy.py#test_removal_refusal_follows_the_owner_and_admin_matrix"
        status: pass
    human_judgment: false
  - id: D3
    description: "Revocation unsubscribes open sockets before waiting for the user lock; a mid-handshake socket is unsubscribed after the lock"
    requirement: MOD-09
    verification:
      - kind: unit
        ref: "backend/tests/test_realtime/test_hub.py#test_revoke_membership_unsubscribes_open_sockets_before_waiting_for_the_user_lock"
        status: pass
      - kind: integration
        ref: "backend/tests/test_realtime/test_ws.py#test_revocation_during_the_handshake_waits_and_then_removes_the_subscription"
        status: pass
    human_judgment: false
  - id: D4
    description: "leave_room takes the rooms row lock first and sends cause left"
    requirement: MOD-09
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_moderation.py#test_leaving_locks_the_room_row_first"
        status: pass
    human_judgment: false
---

# Phase 6 Plan 01: Ban and removal over REST with a cause Summary

**One DELETE route and one service function ban or remove a room member in a single transaction, then revoke every open socket of the target with a cause (removed, banned, left, deleted) under the room row lock.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T16:02:12Z
- **Completed:** 2026-11-28T16:06:25Z
- **Tasks:** 2
- **Files modified:** 14

## Accomplishments
- Tracer: admin DELETE of a member deletes the chat_members row and writes the room_bans row (banned_by the actor), commits, then `hub.revoke_membership(target, chat, cause)` sends `membership.revoked` with the cause to the target's sockets; history, send and members answer 403 and rejoin answers "You are banned from this room".
- Removal matrix of D-01 to D-03 and D-15 with the planned refusal texts and order (room, admin, user, membership, matrix); a removed admin returns as a plain member after an unban.
- `Hub.revoke_membership` unsubscribes the user's open sockets before it waits for the handshake lock.
- `leave_room` takes the rooms row lock first and publishes cause left.

## Task Commits

1. **Task 1: tracer, ban revokes sockets with cause** - `7085d47` (feat)
2. **Task 2: removal matrix, leave lock, edge cases** - `48a2440` (test, RED), `1a50777` (feat, GREEN)

**Plan metadata:** committed with this summary (docs).

## Files Created/Modified
- `backend/app/services/room_moderation.py` - RoomModerationService.remove_member and singleton
- `backend/app/api/v1/endpoints/rooms.py` - DELETE /{chat_id}/members/{user_id}, cause limited to removed and banned
- `backend/app/policy.py` - is_room_admin, removal_refusal
- `backend/app/repositories/chat_member.py` - room_role
- `backend/app/realtime/hub.py` - cause in revoke_membership, synchronous first unsubscribe
- `backend/app/schemas/member.py`, `backend/app/schemas/events.py` - MembershipCause, MembershipRef.cause
- `backend/app/services/room.py` - leave_room cause and room lock
- `backend/tests/` - moderation, policy, hub, ws and membership tests, carol fixtures

## Decisions Made
See key-decisions. Refusal texts D-03 does not list follow the plan: owner on own row "The owner cannot leave the room", non-owner admin on any admin row "Only the owner can ban an admin", unknown user 404 "User not found".

## Deviations from Plan

None - plan executed exactly as written. Two notes: the `removal_refusal` branch-swap mutation survives because the owner's own row is always role admin and the second branch excludes the owner, so the two orders are equivalent; the other mutations (drop admin check, move it after the membership lookup, leave without the lock, drop the owner branch via the policy matrix cases) fail their tests. test_policy's `make_room` creates the owner row as member, so the `is_room_admin` test promotes it to admin as `create_room` does.

**Total deviations:** 0.

## Issues Encountered
None.

## Known Stubs
None.

## Threat Flags
None beyond the plan's threat model (T-06-01 to T-06-05 mitigated: admin check scoped by chat id and kind room, matrix in policy, sockets unsubscribed under the user lock, room row lock, banned_by written).

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Plan 02 can add the fk_rooms_owner_admin backstop; plan 03 the role route; plan 04 reads room_bans (banned_by, created_at). Phase 8 proves the two-connection ban/join race; Phase 9 appends its MUC step after this commit.

## Self-Check: PASSED
- Files exist: room_moderation.py, test_room_moderation.py.
- Commits 7085d47, 48a2440, 1a50777 are ancestors of HEAD.
- Full backend suite: 411 passed; ruff and mypy clean.

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
