---
phase: 06-private-rooms-and-moderation
plan: 06
subsystem: api
tags: [fastapi, invitations, websocket, transactions]

requires:
  - phase: 06-private-rooms-and-moderation
    provides: RoomInvitation repository, invitations router and the invite service from plan 05
provides:
  - RoomService.join_write_step that only inserts the membership and returns its after-commit work; join_room owns the lock and the policy
  - policy.room_ban_refusal shared by join_refusal and invitation accept
  - POST /api/v1/invitations/{chat_id}/accept answering 201 with the room, membership insert and invitation delete in one transaction
  - DELETE /api/v1/invitations/{chat_id} answering 204, reported to no one but the invitee's own sockets
  - invitation.deleted {chat_id} event to every socket of the invitee
affects: [06-10, 06-11, phase-08]

actuals:
  tokens: 9000
  tasks: 2
  commits: 4
plan_head_before: 88d48887d885329d5938f484aae48d35aaf3cdd4
plan_head_after: d4750d38829b636f1361a3ad8e1b904fd9894f13

tech-stack:
  added: []
  patterns:
    - "A shared write step takes no lock and asks no policy; each entry path locks the room and asks its own policy first"
    - "Two writes that must land together run before one commit, with one after-commit closure for both publishes"

key-files:
  created: []
  modified:
    - backend/app/services/room.py
    - backend/app/policy.py
    - backend/app/services/room_invitation.py
    - backend/app/api/v1/endpoints/invitations.py
    - backend/app/schemas/events.py
    - backend/app/schemas/room_invitation.py
    - backend/tests/test_policy.py
    - backend/tests/test_api/test_room_invitations.py
    - backend/tests/test_openapi.py

key-decisions:
  - "A vanished invitation and a vanished room give the same 404 \"This invitation no longer exists\""
  - "Accept answers 201 with the room object, like the public join route"
  - "The one-transaction test injects the failure at the invitation delete and rolls back by hand because the test session is shared with the request"

patterns-established:
  - "Invitee-targeted events publish to user:{id} after commit through one shared helper"

requirements-completed: [ROOM-06, ROOM-05]

coverage:
  - id: D1
    description: "join_write_step only writes; join_room owns the lock and policy; public join unchanged"
    requirement: ROOM-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py, test_rooms.py, test_policy.py (all pass)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Accept joins the room and deletes the invitation in one transaction; every tab of the invitee gets member.joined and invitation.deleted"
    requirement: ROOM-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_accepting_joins_the_room_and_every_tab_of_the_invitee_drops_the_invitation"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_a_failure_between_the_join_and_the_invitation_delete_leaves_neither"
        status: pass
    human_judgment: false
  - id: D3
    description: "Accept refusals: 404 without an invitation or room, 403 for a banned invitee"
    requirement: ROOM-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_accept_without_an_invitation_answers_404"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_a_banned_invitee_cannot_accept"
        status: pass
    human_judgment: false
  - id: D4
    description: "Decline deletes silently, tells only the invitee's sockets, second decline answers 404"
    requirement: ROOM-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_declining_tells_only_the_invitees_tabs_and_creates_no_membership"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 06: Accept and Decline Invitations Summary

**Invitation accept runs the shared join write step and deletes the invitation in one transaction; decline deletes silently; invitation.deleted drops the invitation on every tab of the invitee.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T16:26:00Z
- **Completed:** 2026-11-28T16:30:30Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments
- Split `join_write_step` so it only inserts the membership; `join_room` now locks the room and asks `policy.join_refusal` itself, so public join behaves as before.
- Added `policy.room_ban_refusal`, the one ban text used by public join and accept.
- Added accept (201 with the room) and decline (204) with 404 "This invitation no longer exists" for any missing invitation or room, and 403 for a banned invitee.
- Added the `InvitationDeleted` server event, published only to `user:{invitee_id}`; the inviter is never told about a decline.

## Task Commits

1. **Task 1: join write step only writes** - `842f673` (test), `13f25a5` (feat)
2. **Task 2: accept and decline** - `55e0edf` (test), `d4750d3` (feat)

**Plan metadata:** docs commit (SUMMARY, STATE, ROADMAP)

## Files Created/Modified
- `backend/app/services/room.py` - join_write_step without lock or policy; join_room owns both
- `backend/app/policy.py` - room_ban_refusal
- `backend/app/services/room_invitation.py` - accept, decline, shared publish helper
- `backend/app/api/v1/endpoints/invitations.py` - POST accept, DELETE decline
- `backend/app/schemas/events.py`, `backend/app/schemas/room_invitation.py` - InvitationDeleted, InvitationRef
- `backend/tests/test_policy.py`, `test_api/test_room_invitations.py`, `test_openapi.py` - coverage for the above

## Decisions Made
- A vanished invitation and a vanished room give the same 404 text (D-23 names only "404").
- Accept returns 201 with the room object, matching public join.
- The one-transaction test rolls back by hand because the test session is shared with the request.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. Full backend suite: 497 passed; ruff and mypy clean.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Plans 06-10 and 06-11 can render the inbox and call accept and decline; Phase 8 seeds can call `join_write_step` after their own lock and policy.

## Self-Check: PASSED

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
