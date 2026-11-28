---
phase: 06-private-rooms-and-moderation
plan: 02
subsystem: database
tags: [postgres, sqlalchemy, alembic, constraints, invitations]

requires:
  - phase: 06-private-rooms-and-moderation
    provides: removal matrix and room lock of plan 01 that the owner constraint backs
provides:
  - room_invitations table with key (chat_id, invitee_id) and cascades on room, invitee and inviter
  - RoomInvitation model, RoomInvitationRepository and room_invitation_repository
  - UserRepository.get_by_username exact lookup
  - rooms.owner_role and fk_rooms_owner_admin pinning the owner's chat_members row to admin
affects: [06-03, 06-05, 06-06, phase-07, phase-08]

actuals:
  tokens: 3055
  tasks: 2
  commits: 4
plan_head_before: d9eedaead2ad0c7285d0c6b46778a4712ebb926f
plan_head_after: 17e0615a57e96eea66f84afdf75bb87f1ee5f646

tech-stack:
  added: []
  patterns:
    - "Invariant as a composite foreign key: rooms (chat_id, owner_id, owner_role) references chat_members (chat_id, user_id, role) through a unique key"
    - "make_chat takes a keyword role so room builders seed the owner row as admin"

key-files:
  created:
    - backend/app/models/room_invitation.py
    - backend/app/repositories/room_invitation.py
    - backend/migrations/versions/0007_create_room_invitations.py
    - backend/migrations/versions/0008_pin_room_owner_admin.py
    - backend/tests/test_repositories/test_room_invitation.py
    - backend/tests/test_repositories/test_room.py
  modified:
    - backend/app/models/models.py
    - backend/app/models/room.py
    - backend/app/models/chat_member.py
    - backend/app/repositories/user.py
    - backend/tests/test_repositories/test_user.py
    - backend/tests/test_policy.py
    - backend/tests/test_api/test_rooms.py

key-decisions:
  - "Migrations are 0007 (room_invitations) and 0008 (owner pin), not 0008 and 0009: the real Alembic head was 0006 because Phase 5's 0007_create_attachments has not landed"
  - "owner_role is a plain String(8) with a CHECK, the same type as chat_members.role, so the composite foreign key needs no generated column"
  - "RoomInvitationRepository ships with no custom query; plans 05 and 06 add the ones they call"

patterns-established:
  - "A database constraint backs a policy rule: the 403 text stays in the service, the foreign key is the backstop for every writer"

requirements-completed: [ROOM-06, MOD-01]

duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 02: Room Invitations Table and Owner Pin Summary

**room_invitations table keyed on (chat_id, invitee_id) with three cascades, an exact username lookup, and a composite foreign key that keeps the room owner's membership row at role admin.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T16:07:30Z
- **Completed:** 2026-11-28T16:11:30Z
- **Tasks:** 2
- **Files modified:** 13

## Accomplishments
- Pending invitations have a table, a key that refuses a duplicate and cascades from room, invitee and inviter.
- `UserRepository.get_by_username` resolves lowercase usernames exactly, reserved names included.
- Demoting or deleting the owner's chat_members row fails in the database with `fk_rooms_owner_admin`; a non-owner admin row moves freely.
- Room creation is unchanged; the full backend suite (423 tests), ruff and mypy pass, and Alembic has one head (0008).

## Task Commits

1. **Task 1: room_invitations table, repository, username lookup** - `7c85f49` (test), `2a85d84` (feat)
2. **Task 2: owner membership pinned to admin** - `c7ef5f7` (test), `17e0615` (feat)

**Plan metadata:** docs(06-02) commit following this summary.

## Files Created/Modified
- `backend/app/models/room_invitation.py` - RoomInvitation with room and inviter relationships
- `backend/app/repositories/room_invitation.py` - repository and singleton
- `backend/migrations/versions/0007_create_room_invitations.py` - table and two FK indexes
- `backend/migrations/versions/0008_pin_room_owner_admin.py` - owner_role, CHECK, unique key, new foreign key
- `backend/app/models/room.py`, `backend/app/models/chat_member.py` - owner_role and the constraints
- `backend/app/repositories/user.py` - get_by_username
- `backend/tests/test_repositories/test_room_invitation.py`, `test_room.py`, `test_user.py` - behavior tests
- `backend/tests/test_policy.py`, `backend/tests/test_api/test_rooms.py` - make_chat role keyword, new constraint name, owner_role assert

## Decisions Made
See key-decisions. The plan's own precondition instruction (read `alembic heads`, renumber when it differs) produced 0007 and 0008.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Migration numbers renumbered to 0007 and 0008**
- **Found during:** Task 1
- **Issue:** Plan text assumed Phase 5's 0007 exists; `alembic heads` printed 0006 and Phase 5 is not built.
- **Fix:** Followed the plan's step 1: `0007_create_room_invitations.py` (down_revision 0006) and `0008_pin_room_owner_admin.py` (down_revision 0007).
- **Files modified:** the two migration files
- **Verification:** `alembic heads` shows one head (0008); test_migrations passes
- **Committed in:** `2a85d84`, `17e0615`

**2. [Rule 1 - Bug in plan] Inviter-deletion test uses a second user**
- **Found during:** Task 1
- **Issue:** The plan had alice as both room owner and inviter, but deleting the owner is refused by rooms.owner_id (no ON DELETE), so the inviter cascade could not be exercised on alice.
- **Fix:** That one test invites with carol as inviter and deletes carol; the invitee and chat deletions use alice as inviter as planned.
- **Files modified:** backend/tests/test_repositories/test_room_invitation.py
- **Committed in:** `7c85f49`

---

**Total deviations:** 2 auto-fixed (1 blocking, 1 test-shape)
**Impact on plan:** None on scope. Phase 5's plan 05-02 must now take 0009 or rebase onto 0008 when it is built; its `0007` literal no longer matches this branch.

## Issues Encountered
None. Downgrade of 0007 and 0008 was written to reverse each step but not run against a database (test_migrations covers upgrade and `alembic check` only).

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Threat Flags
None. T-06-06 (owner demotion), T-06-07 (orphan invitations) and T-06-08 (duplicate invitations) are mitigated and tested.

## Next Phase Readiness
Plans 03, 05 and 06 can rely on `fk_rooms_owner_admin`, `pk_room_invitations` (map to 409) and `get_by_username`. Phase 5 migration numbering needs a follow-up before it is executed.

## Self-Check: PASSED
- Created files exist; commits `7c85f49`, `2a85d84`, `c7ef5f7`, `17e0615` are ancestors of HEAD; acceptance greps print the expected counts; pytest 423 passed, ruff and mypy clean, one Alembic head.

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
