---
phase: 08-account-deletion-and-release-readiness
plan: 04
subsystem: realtime
tags: [websocket, fastapi, postgres, account-deletion]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: UserService.delete_account with after-commit steps (plan 01)
provides:
  - UserDeleted ("user.deleted", id only) in the ServerEvent union
  - FriendshipRepository.related_user_ids, RoomInvitationRepository.pending_from_inviter
  - delete_account after-commit chain: close, member.left per non-owned chat, user.deleted, owned-room work, invitation.deleted
  - signed_in_user conftest fixture (extra user plus signed-in client)
  - FK ON DELETE clause table and leftover-record proof
affects: [08-09]

actuals:
  tokens: 7600
  tasks: 3
  commits: 3
plan_head_before: 0cb8df8e5f587c0f0c2335ae105e0a92acaf4a11
plan_head_after: 15ac1559391c769a7c02baf8e979e8106dc89734

tech-stack:
  added: []
  patterns: [one run_after_commit per step, targets collected inside the committed attempt]

key-files:
  created:
    - backend/tests/test_api/test_account_deletion.py
    - backend/tests/test_services/test_account_deletion.py
  modified:
    - backend/app/schemas/events.py
    - backend/app/repositories/friendship.py
    - backend/app/repositories/room_invitation.py
    - backend/app/services/user.py
    - backend/tests/conftest.py
    - backend/tests/test_openapi.py
    - backend/tests/test_api/test_users.py

key-decisions:
  - "user.deleted publishes before the owned-room work, because that work unsubscribes members from the room topics"
  - "member.left goes through hub.revoke_membership(..., left) for every non-owned chat, dialogs included"
  - "invitation.deleted publishes through hub.publish directly: services/room_invitation imports services/user (K012)"

requirements-completed: [AUTH-10, AUTH-11]

duration: 7 min
completed: 2026-11-29
status: complete
---

# Phase 8 Plan 04: Deletion Announcements and Leftover Proof Summary

**After the commit, deleting alice sends member.left in each non-owned chat, one id-only user.deleted to every chat and related user, and invitation.deleted to invitees of her cancelled invitations; tests pin the ON DELETE clause of every user FK and what survives.**

## Performance

- **Duration:** 7 min
- **Tasks:** 3
- **Files modified:** 9

## Accomplishments
- `user.deleted` reaches each socket once (publish_union), after member.left frames and before an owned room's membership.revoked; unrelated sockets stay silent, no friendship.deleted is sent.
- Invitees of invitations alice sent into rooms she did not own get invitation.deleted; accepting afterwards gives the same 404 as for a deleted room.
- Each after-commit step has its own run_after_commit; a failing publish_union does not skip the invitation step.
- 18-case FK table (pg_constraint.confdeltype) plus survival scenario: messages and files keep author/uploader null, alice's room bans stay with banned_by null and are liftable, dialogs outlive one participant and keep the chats row after both leave, relations and invitations are gone, email can register again, a second session gets 401 on ranged and plain downloads while bob still gets 206.

## Task Commits

1. **Task 1: member.left and user.deleted** - `cd38ca5` (feat)
2. **Task 2: invitation.deleted and step isolation** - `188564b` (feat)
3. **Task 3: leftover-record and FK proof** - `15ac155` (test)

## Files Created/Modified
- `backend/app/schemas/events.py` - DeletedUserRef, UserDeleted in the union
- `backend/app/services/user.py` - target collection in the committed attempt and the extended after-commit chain
- `backend/app/repositories/friendship.py` - related_user_ids (six-way union over friendships, requests, user bans)
- `backend/app/repositories/room_invitation.py` - pending_from_inviter (rooms the inviter does not own)
- `backend/tests/test_api/test_account_deletion.py`, `backend/tests/test_services/test_account_deletion.py` - socket and record proof
- `backend/tests/conftest.py` - signed_in_user fixture
- `backend/tests/test_api/test_users.py` - expects user.deleted before membership.revoked

## Decisions Made
See key-decisions. Mutation checks (K020): moving user.deleted after the owned-room work, excluding owned chats from the topics, per-topic publish and merging the invitation step into the user.deleted step each fail a test; switching Message/RoomBan/Attachment user FKs to CASCADE fails the FK table and survival tests.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Existing deletion tests expected membership.revoked first**
- **Found during:** Task 1
- **Issue:** two plan-01 tests in test_users.py read bob's first frame as membership.revoked; D-38 puts user.deleted first.
- **Fix:** both assert user.deleted, then membership.revoked.
- **Files modified:** backend/tests/test_api/test_users.py
- **Committed in:** cd38ca5

**2. [Rule 3 - Blocking] Table name in the FK table**
- **Found during:** Task 3
- **Issue:** the plan names `user_sessions`; the table is `sessions`.
- **Fix:** the FK case uses `sessions`.
- **Committed in:** 15ac155

**3. [Rule 3 - Blocking] Shared fixture instead of per-file copy**
- **Issue:** Tasks 1 and 2 need extra signed-in users (erin, frank); services tests need one too.
- **Fix:** one `signed_in_user` fixture in conftest.py (K010).
- **Committed in:** 15ac155

---

**Total deviations:** 3 auto-fixed (1 bug, 2 blocking). **Impact on plan:** none on behavior; no clause defect found, no migration needed.

## Issues Encountered
None. Frontend `frontend/src/api/schema.d.ts` is generated from the OpenAPI schema and was not regenerated here; plan 09 consumes user.deleted in the browser.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Plan 09 can handle `user.deleted` (id only, idempotent against member.left) and regenerate the TS types.

## Self-Check: PASSED
- Files exist: both test_account_deletion.py files, conftest fixture, events/repository changes.
- Commits `cd38ca5`, `188564b`, `15ac155` are ancestors of HEAD (commits between them from another session are not counted).
- Full backend suite 874 passed; ruff and mypy clean.
