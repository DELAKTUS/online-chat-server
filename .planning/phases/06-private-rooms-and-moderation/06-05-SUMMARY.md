---
phase: 06-private-rooms-and-moderation
plan: 05
subsystem: api
tags: [fastapi, invitations, websocket, pydantic]

requires:
  - phase: 06-private-rooms-and-moderation
    provides: RoomInvitation model and repository, room lock, banned_room_ids from plans 01 to 04
provides:
  - Username Annotated type shared by registration and every lookup, with UserService.get_by_username raising the 404 naming the missing user
  - POST /api/v1/rooms/{chat_id}/invitations answering 201 with the Invitation object and the D-23 refusals
  - invitation.created event delivered to every socket of the invitee only
  - GET /api/v1/invitations/ answering the caller's pending invitations, unpaged
  - policy.invite_refusal where Phase 7 adds its user-ban branch
affects: [06-06, 06-10, 06-11, phase-07]

actuals:
  tokens: 6000
  tasks: 2
  commits: 4
plan_head_before: f9383321bad99d5076b6014a77859e2f9faddeb2
plan_head_after: 823dde97580cc98c9d6d90526f78076c232a91b3

tech-stack:
  added: []
  patterns:
    - "One Annotated username type lowercases and pattern-checks; the reserved-name refusal stays in UserCreate only"
    - "A refusal chain reads the room under its lock, asks the policy, resolves the target on the server, then maps the duplicate by constraint name"

key-files:
  created:
    - backend/app/services/room_invitation.py
    - backend/app/api/v1/endpoints/invitations.py
    - backend/tests/test_api/test_room_invitations.py
    - backend/tests/test_schemas/test_room_invitation.py
    - backend/tests/test_services/test_user.py
  modified:
    - backend/app/schemas/user.py
    - backend/app/schemas/room_invitation.py
    - backend/app/schemas/events.py
    - backend/app/policy.py
    - backend/app/repositories/room_invitation.py
    - backend/app/services/user.py
    - backend/app/api/v1/endpoints/rooms.py
    - backend/app/api/v1/api.py
    - backend/tests/test_openapi.py

key-decisions:
  - "The pending-invitations list is unpaged and unordered, as the plan recorded (RESEARCH Open Question 2)"
  - "A non-member inviting gets 403 \"You are not a member of this room\" (not listed in D-23)"
  - "The outsider and banned-user tests use the conftest dave fixture; no extra erin user was needed"

patterns-established:
  - "Invitee-targeted events publish to user:{id} after commit from the loaded row"

requirements-completed: [ROOM-06, ROOM-05]

coverage:
  - id: D1
    description: "A member of a private room invites by exact, case-insensitive username; the 201 body carries room, inviter and created_at"
    requirement: ROOM-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_a_member_invites_and_only_the_invitees_sockets_hear_about_it"
        status: pass
    human_judgment: false
  - id: D2
    description: "Every refusal (missing room, non-member, public room, unknown name, self, member, banned, duplicate) answers its exact text and writes nothing"
    requirement: ROOM-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "invitation.created reaches both tabs of the invitee and nobody else"
    requirement: ROOM-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_a_member_invites_and_only_the_invitees_sockets_hear_about_it"
        status: pass
    human_judgment: false
  - id: D4
    description: "The invitee lists only their own pending invitations"
    requirement: ROOM-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_invitations.py#test_the_inbox_lists_only_the_callers_pending_invitations"
        status: pass
    human_judgment: false
  - id: D5
    description: "Registration still refuses reserved names while the invite field accepts them"
    verification:
      - kind: unit
        ref: "backend/tests/test_schemas/test_user.py#test_username_reserved_rejected"
        status: pass
      - kind: unit
        ref: "backend/tests/test_schemas/test_room_invitation.py"
        status: pass
    human_judgment: false

duration: 4 min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 05: Invite by Username Summary

**Members of a private room invite an exact username with the specific D-23 refusals, the invitee's tabs get invitation.created live, and the invitee lists pending invitations, on one shared lowercase username field and 404 lookup helper.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T16:22:10Z
- **Completed:** 2026-11-28T16:25:30Z
- **Tasks:** 2
- **Files modified:** 14

## Accomplishments
- Username type and UserService.get_by_username shared by registration and every route that takes a username
- Invite route with the refusal chain in order, duplicate mapped from pk_room_invitations
- InvitationCreated added to ServerEvent and published to user:{invitee_id} after commit
- GET /api/v1/invitations/ returns the caller's pending invitations

## Task Commits

1. **Task 1: shared username field and lookup helper** - `07ea382` (test), `1249ce2` (feat)
2. **Task 2: invite, event and inbox** - `3000c41` (test), `823dde9` (feat)

## Files Created/Modified
- `backend/app/schemas/user.py` - Username type, reserved check stays in UserCreate
- `backend/app/schemas/room_invitation.py` - InvitationCreate and Invitation
- `backend/app/services/user.py` - get_by_username
- `backend/app/services/room_invitation.py` - invite and list_for_user
- `backend/app/policy.py` - invite_refusal
- `backend/app/repositories/room_invitation.py` - get_loaded and list_for_invitee
- `backend/app/schemas/events.py` - InvitationCreated
- `backend/app/api/v1/endpoints/rooms.py`, `invitations.py`, `api.py` - routes and router registration

## Decisions Made
None - followed plan as specified.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Known Stubs
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Plan 06 adds accept and decline on top of the invitation rows; plans 10 and 11 render the invitee side and the invite form. Full backend suite: 490 passed; ruff and mypy clean.

## Self-Check: PASSED

All created files exist; commits 07ea382, 1249ce2, 3000c41, 823dde9 are on the branch.

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
