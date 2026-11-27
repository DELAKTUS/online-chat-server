---
phase: 02-realtime-room-chat
plan: 07
subsystem: api
tags: [fastapi, sqlalchemy, postgres, websocket, membership]

requires:
  - phase: 02-realtime-room-chat
    provides: rooms, chat_members and room_bans tables, RoomService.create_write_step, hub.revoke_membership, room_ban_repository.banned_chat_ids
provides:
  - POST /api/v1/rooms/{chat_id}/join (201, room object) and POST /api/v1/rooms/{chat_id}/leave (204)
  - RoomRepository.get_for_update locking the rooms row, the lock Phase 6 ban and removal must also take
  - policy.join_refusal and policy.can_leave
  - RoomService.join_write_step, join_room, leave_room
affects: [02-08, phase-06-moderation, phase-08-seed]

actuals:
  tokens: 4200
  tasks: 2
  commits: 4
plan_head_before: fa805788dae268ef806bbe4376ba4ae0b130c171
plan_head_after: 1397407e7b3fc3d4004b1ebc9b264039532b2929

tech-stack:
  added: []
  patterns: [write step returns after-commit work, row lock before policy check, leave goes through hub.revoke_membership]

key-files:
  created:
    - backend/tests/test_api/test_room_membership.py
  modified:
    - backend/app/repositories/room.py
    - backend/app/repositories/chat.py
    - backend/app/policy.py
    - backend/app/services/room.py
    - backend/app/api/v1/endpoints/rooms.py
    - backend/tests/test_policy.py

key-decisions:
  - "Join reads the chat's last_seq through a new ChatRepository.last_seq (a column select) instead of chat_repository.get, so the value is never an identity-map copy"
  - "join_refusal returns the refusal text, private checked before ban"

requirements-completed: [ROOM-04, ROOM-07]

coverage:
  - id: D1
    description: "Join a public room: 201 with room object, member row with last_read_seq at the chat's last_seq, live delivery and member.joined"
    requirement: ROOM-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_join_answers_201_and_starts_bob_with_nothing_unread_and_live_messages"
        status: pass
    human_judgment: false
  - id: D2
    description: "Private room, banned user, duplicate join and unknown room are refused with 403, 403, 409, 404"
    requirement: ROOM-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_joining_a_private_room_answers_403"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_joining_a_room_that_banned_the_caller_answers_403"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_joining_twice_answers_409"
        status: pass
    human_judgment: false
  - id: D3
    description: "Leave answers 204, revokes the leaver's sockets, tells the others, and no later room event reaches the leaver"
    requirement: ROOM-07
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_leave_answers_204_cuts_bobs_sockets_and_tells_the_others"
        status: pass
    human_judgment: false
  - id: D4
    description: "Owner cannot leave; non-member and unknown room answer 404"
    requirement: ROOM-07
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_the_owner_cannot_leave"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 02 Plan 07: Join and Leave Rooms Summary

**Join a public room under a rooms-row lock with ban and privacy refusals, and leave through hub.revoke_membership so the leaver's sockets lose the room at once**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-27T22:27:00Z
- **Completed:** 2026-11-27T22:30:00Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- `POST /rooms/{chat_id}/join` answers 201 with the room; the new member starts with `last_read_seq` equal to the chat's `last_seq`, is subscribed after commit and announced with `member.joined`
- Join refuses private rooms and banned callers with 403, duplicates with 409 (`pk_chat_members`), unknown rooms with 404
- `POST /rooms/{chat_id}/leave` answers 204, sends `membership.revoked` to the leaver's sockets and `member.left` to the room; the owner gets 403 and a non-member 404

## Task Commits

1. **Task 1: Join a public room unless banned** - `360acd2` (test), `6bba365` (feat)
2. **Task 2: Leave a room through the lost-access path** - `f9ae815` (test), `1397407` (feat)

**Plan metadata:** committed after this summary (docs: complete plan)

## Files Created/Modified
- `backend/app/repositories/room.py` - `get_for_update` (FOR UPDATE OF rooms with the owner eager-loaded)
- `backend/app/repositories/chat.py` - `last_seq` column read
- `backend/app/policy.py` - `join_refusal`, `can_leave`
- `backend/app/services/room.py` - `join_write_step`, `join_room`, `leave_room`
- `backend/app/api/v1/endpoints/rooms.py` - join and leave routes
- `backend/tests/test_api/test_room_membership.py` - join and leave over REST and sockets
- `backend/tests/test_policy.py` - `join_refusal` and `can_leave` decisions

## K020 Mutation Proof

| Mutation | Result |
|----------|--------|
| drop the ban branch in `join_refusal` | ban API test and ban policy test fail |
| `last_read_seq` fixed to 0 | join test fails (0 == 2) |
| drop `subscribe_user` in the join after-commit | join test fails (bob's socket never receives) |
| skip `revoke_membership` in leave | leave test fails (bob's socket keeps getting events) |
| invert `can_leave` | owner, member-leave, private-leave and policy tests fail |

## Decisions Made
- Added `ChatRepository.last_seq` (a column select) rather than reading `chat_repository.get(...).last_seq`: it returns the committed value and cannot be an identity-map copy, and it avoids a `None` branch for a row the FK guarantees.
- `join_refusal` checks private before ban, so a private room never reveals ban state.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added ChatRepository.last_seq**
- **Found during:** Task 1
- **Issue:** the plan reads `chat_repository.get(db, chat_id).last_seq`; `get` returns `Chat | None` (mypy rejects the attribute access) and an identity-map copy that `next_seq`'s UPDATE does not refresh
- **Fix:** one-method repository addition selecting the column
- **Files modified:** backend/app/repositories/chat.py
- **Commit:** 6bba365

---

**Total deviations:** 1 auto-fixed (1 blocking). **Impact:** one extra file touched, no behavior change from the plan.

## Issues Encountered
None

## Known Stubs
None

## Threat Flags
None

## Next Phase Readiness
- `join_write_step` is ready for the Phase 8 seed; `get_for_update` is the lock Phase 6 ban and removal must take (T-02-23).
- Full backend suite: 229 passed; ruff and mypy clean.

## Self-Check: PASSED
- Files: test_room_membership.py, services/room.py, policy.py, repositories/room.py found
- Commits 360acd2, 6bba365, f9ae815, 1397407 are ancestors of HEAD
- Acceptance greps: with_for_update 1, invitation text 1, revoke_membership 1, owner text 1

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*
