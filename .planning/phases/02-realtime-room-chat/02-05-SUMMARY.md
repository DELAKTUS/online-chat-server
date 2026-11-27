---
phase: 02-realtime-room-chat
plan: 05
subsystem: rooms
tags: [fastapi, sqlalchemy, alembic, postgres, websocket, rooms]

requires:
  - phase: 02-realtime-room-chat
    provides: chats and chat_members tables, hub with subscribe_user and run_after_commit, ws fixtures, D-08 owner-id-column decision
provides:
  - rooms and room_bans tables with named constraints, owner kept a member by fk_rooms_owner_member
  - Room and RoomBan models, RoomRepository
  - RoomCreate, Room, Member schemas and the MemberJoined event
  - RoomService.create_write_step and create_room
  - POST /api/v1/rooms/
affects: [02-18, 02-06, 02-08, phase-06, phase-08]

actuals:
  tokens: 4830
  tasks: 2
  commits: 2
plan_head_before: bcbe253a02cd05238d211a34d3abd68e4a35e66c
plan_head_after: b268867e14e23530bc920ae719458bd0a4005e0f
commits: 2

tech-stack:
  added: []
  patterns:
    - "Write step returns its after-commit work; the service commits, then runs it through run_after_commit"
    - "Unique constraint name mapped to 409 on IntegrityError, no pre-check"

key-files:
  created:
    - backend/migrations/versions/0005_create_rooms.py
    - backend/app/models/room.py
    - backend/app/models/room_ban.py
    - backend/app/repositories/room.py
    - backend/app/schemas/room.py
    - backend/app/schemas/member.py
    - backend/app/services/room.py
    - backend/app/api/v1/endpoints/rooms.py
    - backend/tests/test_api/test_rooms.py
  modified:
    - backend/app/models/models.py
    - backend/app/schemas/events.py
    - backend/app/api/v1/api.py

key-decisions:
  - "Room.owner is a relationship on owner_id to users; the composite fk_rooms_owner_member to chat_members is a table-level constraint only, so the ORM sees one unambiguous path"
  - "Wire enums RoomVisibility and MemberRole use StrEnum (a str Enum) because ruff UP042 rejects (str, Enum) and lint suppressions are forbidden"
  - "Owner is stored as chat_members role admin; the member.joined event reports role owner"

requirements-completed: [ROOM-01, ROOM-07]

coverage:
  - id: D1
    description: "POST /api/v1/rooms/ creates a public or private room, creator becomes owner and admin member, 201 with owner object"
    requirement: "ROOM-01"
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_rooms.py#test_create_answers_201_with_the_room_and_makes_the_creator_owner"
        status: pass
    human_judgment: false
  - id: D2
    description: "Room name and description validation (3-32 chars a-z 0-9 . _ -, description at most 200 and single line)"
    requirement: "ROOM-01"
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_rooms.py#test_bad_name_answers_422"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_rooms.py#test_bad_description_answers_422"
        status: pass
    human_judgment: false
  - id: D3
    description: "Room names are unique in any letter case; duplicate answers 409 from uq_rooms_name"
    requirement: "ROOM-01"
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_rooms.py#test_name_is_lowercased_and_taken_in_any_letter_case"
        status: pass
    human_judgment: false
  - id: D4
    description: "Database refuses removing the owner's chat_members row (fk_rooms_owner_member)"
    requirement: "ROOM-07"
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_rooms.py#test_database_refuses_removing_the_owners_membership"
        status: pass
    human_judgment: false
  - id: D5
    description: "Creator's open sockets are subscribed after commit and receive member.joined with role owner"
    requirement: "ROOM-01"
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_rooms.py#test_creators_open_socket_receives_member_joined_and_is_subscribed_after_commit"
        status: pass
    human_judgment: false
  - id: D6
    description: "Two truly parallel creates of one name end with one room and one 409"
    verification: []
    human_judgment: true
    rationale: "The savepoint test fixture shares one connection, so parallel inserts are not reproduced; uq_rooms_name guarantees one winner (plan backstop)"

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 05: Rooms Table and Create Room Summary

**Migration 0005 (rooms, room_bans) with a composite foreign key that keeps the owner a member, plus POST /api/v1/rooms/ whose write step returns its after-commit subscribe and member.joined work.**

## Performance

- **Duration:** 3 min
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments

- rooms table: name CHECK (lowercase ASCII, 3-32), unique name, description CHECK (200), visibility CHECK, owner_id plus composite fk_rooms_owner_member; room_bans table (read-only in Phase 2).
- Create path: chat row, owner's admin chat_members row, then room row in one transaction; 409 "This room name is taken" mapped from uq_rooms_name with no pre-check.
- After commit the creator's sockets join chat:{id} and the topic receives member.joined with role owner.
- Full backend suite (187 tests), ruff and mypy pass.

## Task Commits

1. **Task 1: Rooms and room bans in the database** - `36af74b` (feat)
2. **Task 2: Create a room** - `b268867` (feat)

**Plan metadata:** docs commit (complete plan 02-05)

## K020 Mutation Proofs

- Removed `fk_rooms_owner_member` from the Room model: `test_database_refuses_removing_the_owners_membership` failed with "DID NOT RAISE IntegrityError"; restored.
- Changed the `uq_rooms_name` mapping to a different name: `test_name_is_lowercased_and_taken_in_any_letter_case` failed with the raw IntegrityError; restored.
- Removed the `hub.subscribe_user` call: `test_creators_open_socket_receives_member_joined_and_is_subscribed_after_commit` failed with TimeoutError; restored.

## Decisions Made

See key-decisions in the frontmatter.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] StrEnum instead of (str, Enum)**
- **Found during:** Task 2 (ruff check)
- **Issue:** ruff UP042 fails on `class X(str, Enum)`; suppressions are forbidden by K025
- **Fix:** `RoomVisibility` and `MemberRole` subclass `StrEnum`, which is still a str Enum on the wire
- **Files modified:** backend/app/schemas/room.py, backend/app/schemas/member.py
- **Committed in:** b268867

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** None on behavior or wire shape.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Threat Flags

None. T-02-15 (lowercase ASCII CHECK and unique name) and T-02-16 (owner_id from the session user only, composite FK) are implemented as planned.

## Next Phase Readiness

- Plan 18 can add the public catalog on the rooms table; Phase 8 seed can call `RoomService.create_write_step` in its own transaction.
- Plan 08's members endpoint can return the `Member` schema unchanged.

## Self-Check: PASSED

- All created files exist; commits 36af74b, b268867 are ancestors of HEAD; full pytest, ruff and mypy pass.

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*
