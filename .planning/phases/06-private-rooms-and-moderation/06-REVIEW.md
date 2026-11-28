---
phase: 06-private-rooms-and-moderation
reviewed: 2026-11-29T00:00:00Z
depth: standard
files_reviewed: 82
files_reviewed_list:
  - backend/app/api/v1/api.py
  - backend/app/api/v1/endpoints/invitations.py
  - backend/app/api/v1/endpoints/rooms.py
  - backend/app/models/chat_member.py
  - backend/app/models/models.py
  - backend/app/models/room.py
  - backend/app/models/room_ban.py
  - backend/app/models/room_invitation.py
  - backend/app/policy.py
  - backend/app/realtime/hub.py
  - backend/app/repositories/attachment.py
  - backend/app/repositories/chat.py
  - backend/app/repositories/chat_member.py
  - backend/app/repositories/room_ban.py
  - backend/app/repositories/room_invitation.py
  - backend/app/repositories/user.py
  - backend/app/schemas/events.py
  - backend/app/schemas/member.py
  - backend/app/schemas/room.py
  - backend/app/schemas/room_ban.py
  - backend/app/schemas/room_invitation.py
  - backend/app/schemas/user.py
  - backend/app/services/room.py
  - backend/app/services/room_invitation.py
  - backend/app/services/room_moderation.py
  - backend/app/services/user.py
  - backend/migrations/versions/0007_create_room_invitations.py
  - backend/migrations/versions/0008_pin_room_owner_admin.py
  - backend/tests/conftest.py
  - backend/tests/test_api/test_messages.py
  - backend/tests/test_api/test_room_bans.py
  - backend/tests/test_api/test_room_delete.py
  - backend/tests/test_api/test_room_files.py
  - backend/tests/test_api/test_room_invitations.py
  - backend/tests/test_api/test_room_membership.py
  - backend/tests/test_api/test_room_moderation.py
  - backend/tests/test_api/test_room_roles.py
  - backend/tests/test_api/test_room_settings.py
  - backend/tests/test_api/test_rooms.py
  - backend/tests/test_openapi.py
  - backend/tests/test_policy.py
  - backend/tests/test_realtime/test_hub.py
  - backend/tests/test_realtime/test_ws.py
  - backend/tests/test_repositories/test_room.py
  - backend/tests/test_repositories/test_room_invitation.py
  - backend/tests/test_repositories/test_user.py
  - backend/tests/test_schemas/test_room_invitation.py
  - backend/tests/test_services/test_room.py
  - backend/tests/test_services/test_user.py
  - frontend/src/App.test.tsx
  - frontend/src/App.tsx
  - frontend/src/api/schema.d.ts
  - frontend/src/chats/useChats.ts
  - frontend/src/chats/useInvitations.ts
  - frontend/src/chats/useMembers.ts
  - frontend/src/components/AppLayout.test.tsx
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/ConfirmDialog.tsx
  - frontend/src/components/MessageList.tsx
  - frontend/src/components/MessageRow.tsx
  - frontend/src/components/RightPanel.test.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/dates.ts
  - frontend/src/pages/ChatPage.test.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/pages/PrivateRoomsPage.test.tsx
  - frontend/src/pages/PrivateRoomsPage.tsx
  - frontend/src/rooms/AdminsTab.tsx
  - frontend/src/rooms/BannedUsersTab.tsx
  - frontend/src/rooms/InviteForm.tsx
  - frontend/src/rooms/ManageRoomDialog.test.tsx
  - frontend/src/rooms/ManageRoomDialog.tsx
  - frontend/src/rooms/MembersTab.tsx
  - frontend/src/rooms/SettingsTab.tsx
  - frontend/src/rooms/moderation.ts
  - frontend/src/state/chatStore.ts
  - frontend/src/ws/events.test.ts
  - frontend/src/ws/events.ts
  - frontend/src/ws/socket.test.ts
  - frontend/src/ws/socket.ts
  - scripts/explain_plans.py
  - scripts/ws_smoke.py
findings:
  critical: 0
  warning: 3
  info: 7
  total: 10
  necessity: 1
status: issues_found
---

# Phase 6: Code Review Report

**Reviewed:** 2026-11-29T00:00:00Z
**Depth:** standard
**Files Reviewed:** 82
**Status:** issues_found

## Summary

Reviewed the Phase 6 backend (invitations, bans, roles, settings, delete), the Manage room frontend, and the harness scripts. Authorization is sound: every moderation route locks the room row first, asks `app/policy.py`, and updates the hub after commit. The owner-pinning FK holds. No security or data-loss blocker was found.

Verified by running: `tsc --noEmit`, `biome check`, `ruff check` all clean. 373 backend tests and 367 frontend tests pass. `alembic upgrade head` on a fresh Postgres 18 succeeds, `alembic check` reports no drift, and 0008 downgrades to 0006 and upgrades again.

Documented decisions (06-CONTEXT D-02: a non-owner admin may demote an admin and then ban them; D-16: unban emits no event) were not treated as defects. No structural findings or external reviewer evidence were provided.

## Warnings

### WR-01: invite() can fail the request after the invitation is committed

**File:** `backend/app/services/room_invitation.py:64-67`
**Issue:** The invitation is committed at line 52. Line 64 then re-reads it with `get_loaded` in a new transaction and asserts it exists. The room lock is released at commit, so a concurrent `update_settings` to public (which runs `delete_for_room`), a room delete, or the invitee's decline can remove the row first. The assert then raises `AssertionError` and the inviter gets a 500 for an invitation that was created. The rule file says a failure after the commit never fails the request. The `assert` is also stripped under `python -O`, which would turn the failure into an `InvitationSchema.model_validate(None)` error.
**Fix:** Load before the commit and keep the data:
```python
await room_invitation_repository.create(db, obj_in={...})
loaded = await room_invitation_repository.get_loaded(db, chat_id=chat_id, invitee_id=invitee_id)
event = InvitationCreated(invitation=InvitationSchema.model_validate(loaded))
await db.commit()
```
Then publish `event` in the after-commit step and drop the assert. (`expire_on_commit=False` keeps `loaded` readable.)

### WR-02: One failing post-commit step skips every later step in the same callback

**File:** `backend/app/services/room.py:205-219` (same shape at `room.py:188-194` and `room_invitation.py:101-103`)
**Issue:** `delete_write_step.after_commit` revokes each member in a loop, then notifies invitees, then unlinks blobs. `run_after_commit` catches only at the outer level. If `revoke_membership` raises for one member (the test `test_a_failing_revocation_is_logged_and_the_room_stays_deleted` codifies this), the remaining members are never revoked and no blob is unlinked. The room's files then stay on disk after the owner was told they are deleted permanently. The blob loop catches only `OSError`. In `update_settings`, a failing `RoomUpdated` publish skips the `InvitationDeleted` publishes, and in `accept`, a failing `join_work()` skips `publish_deleted`, which leaves a stale invitation on the invitee's other tabs.
**Fix:** Make each independent step its own guarded unit, for example run blob removal first, or wrap each loop body:
```python
for member_id in member_ids:
    await run_after_commit(lambda m=member_id: hub.revoke_membership(m, chat_id, MembershipCause.deleted))
```
Give the blob unlink its own `run_after_commit` call, and do the same for the invitee publishes.

### WR-03: Single-use write-step helpers split out of their only caller

**File:** `backend/app/services/room.py:36-67` and `room.py:199-221`
**Category:** necessity
**Issue:** `create_write_step` is called only by `create_room`, and `delete_write_step` only by `delete_room` (`grep` over `backend/app` and `scripts` finds one call site each). They return `(Room, AfterCommit)` pairs so a second service could compose them, but no second service does. This is generality without an instance, and K008 says to extract only on reuse. `join_write_step` is different: `join_room` and `accept` both call it.
**Fix:** Inline both into `create_room` and `delete_room`. Re-extract when a second caller exists.

## Info

### IN-01: Row-id upper bound literal repeated eight times

**File:** `backend/app/api/v1/endpoints/rooms.py:98` and `:135`, `backend/app/schemas/events.py:125` and `:143`, `backend/app/api/dependencies.py:13`, `backend/app/schemas/message.py:58`, `backend/app/api/v1/endpoints/sessions.py:17`, `backend/app/api/v1/endpoints/attachments.py:18`
**Issue:** `2147483647` is the int4 maximum and appears as a bare literal in eight places. This phase adds two of them.
**Fix:** Define one `MAX_INT4 = 2147483647` (next to `RowId` or in `schemas/pagination.py`) and import it.

### IN-02: RoomUpdate departs from the schema rules

**File:** `backend/app/schemas/room.py:45-47`
**Issue:** The service rules ask for an `Update` schema with every field optional. `RoomUpdate` subclasses `RoomCreate` and makes all three fields required (full-replace PUT). The behavior is consistent (the client always sends all three fields), but it is an undocumented deviation from the rule file.
**Fix:** Keep PUT semantics and note the deviation where the rule is recorded, or switch to PATCH with optional fields.

### IN-03: EXPLAIN harness misses a new large-table query and has no environment guard

**File:** `scripts/explain_plans.py:296-369` and `:203-224`
**Issue:** Phase 6 adds `attachment_repository.storage_keys_by_chat` (a read over `attachments`, a K029 large table) but the `calls` table does not exercise it. Separately, `reset_dead_tuples` runs `VACUUM FULL` on `users`, `chats`, `messages` and `attachments` through the app's `engine`. The only guard is the `random_page_cost` check, so a mis-set `DATABASE_URL` takes `ACCESS EXCLUSIVE` locks on a real database.
**Fix:** Add `"storage keys of a room": lambda: attachment_repository.storage_keys_by_chat(db, chat_id=big)`. Refuse to run unless the database name or host matches the Compose dev database.

### IN-04: Admins and Members tabs show nothing when the member list fails

**File:** `frontend/src/rooms/AdminsTab.tsx:14-19`, `frontend/src/rooms/MembersTab.tsx:38`
**Issue:** Both tabs read `members.data ?? []` and ignore `members.isError`. `AdminsTab` returns `null` when there is no owner row, so a failed or loading member query shows a blank tab, while `BannedUsersTab` shows its error.
**Fix:** Render `errorMessage(members.error)` when `members.isError`, as `BannedUsersTab` does.

### IN-05: Invite form keeps a stale success or error line while typing

**File:** `frontend/src/rooms/InviteForm.tsx:30-39`
**Issue:** `SettingsTab` calls `save.reset()` on every field change. `InviteForm` never resets, so "Invitation sent to bob." (or the last error) stays on screen while the next username is typed.
**Fix:** Call `invite.reset()` in the input's `onChange`.

### IN-06: Pending invitations have no defined order

**File:** `backend/app/repositories/room_invitation.py:30-34`
**Issue:** `list_for_invitee` has no `ORDER BY`. The Private Rooms page renders the list as returned, so the order can change between loads.
**Fix:** `.order_by(RoomInvitation.created_at, RoomInvitation.chat_id)`.

### IN-07: join answers 403 for a private room and 404 for a missing one

**File:** `backend/app/services/room.py:116-121`
**Issue:** Any authenticated user can probe sequential chat ids on `POST /rooms/{id}/join`. A private room answers 403 "can be joined only by invitation" and a missing id answers 404, so private room existence leaks (no name or content). `join_refusal` is evaluated after the existence check.
**Fix:** Answer 404 "Room not found" for a private room when the caller has no pending invitation. Accept the leak and record it if the 403 text is required by spec.

---

_Reviewed: 2026-11-29T00:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
