---
phase: 06-private-rooms-and-moderation
verified: 2026-11-29T00:15:00Z
status: human_needed
score: 5/5 must-haves verified
covered_files: [".planning/phases/06-private-rooms-and-moderation/06-01-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-01-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-02-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-02-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-03-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-03-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-04-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-04-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-05-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-05-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-06-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-06-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-07-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-07-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-08-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-08-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-09-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-09-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-10-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-10-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-11-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-11-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-12-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-12-SUMMARY.md",".planning/phases/06-private-rooms-and-moderation/06-13-PLAN.md",".planning/phases/06-private-rooms-and-moderation/06-13-SUMMARY.md","backend/app/api/v1/api.py","backend/app/api/v1/endpoints/invitations.py","backend/app/api/v1/endpoints/rooms.py","backend/app/models/chat_member.py","backend/app/models/models.py","backend/app/models/room.py","backend/app/models/room_ban.py","backend/app/models/room_invitation.py","backend/app/policy.py","backend/app/realtime/hub.py","backend/app/repositories/attachment.py","backend/app/repositories/chat.py","backend/app/repositories/chat_member.py","backend/app/repositories/room_ban.py","backend/app/repositories/room_invitation.py","backend/app/repositories/user.py","backend/app/schemas/events.py","backend/app/schemas/member.py","backend/app/schemas/room.py","backend/app/schemas/room_ban.py","backend/app/schemas/room_invitation.py","backend/app/schemas/user.py","backend/app/services/room.py","backend/app/services/room_invitation.py","backend/app/services/room_moderation.py","backend/app/services/user.py","backend/migrations/versions/0007_create_room_invitations.py","backend/migrations/versions/0008_pin_room_owner_admin.py","frontend/src/App.tsx","frontend/src/chats/useChats.ts","frontend/src/chats/useInvitations.ts","frontend/src/chats/useMembers.ts","frontend/src/components/AppLayout.tsx","frontend/src/components/ConfirmDialog.tsx","frontend/src/components/MessageList.tsx","frontend/src/components/MessageRow.tsx","frontend/src/components/RightPanel.tsx","frontend/src/dates.ts","frontend/src/pages/ChatPage.tsx","frontend/src/pages/PrivateRoomsPage.tsx","frontend/src/rooms/AdminsTab.tsx","frontend/src/rooms/BannedUsersTab.tsx","frontend/src/rooms/InviteForm.tsx","frontend/src/rooms/ManageRoomDialog.tsx","frontend/src/rooms/MembersTab.tsx","frontend/src/rooms/SettingsTab.tsx","frontend/src/rooms/moderation.ts","frontend/src/state/chatStore.ts","frontend/src/ws/events.ts","frontend/src/ws/socket.ts","scripts/explain_plans.py","scripts/ws_smoke.py"]
covered_digest: "v4:sha256:c06f2a2a4ab200da8e2f91968be9c85e4883c3c3de041121e3527fd0c4a5a87a"
behavior_unverified: 0
overrides_applied: 0
deferred:
  - truth: "A join or accept racing a ban or unban of the same user never leaves the user both a member and banned (two-connection proof)"
    addressed_in: "Phase 8"
    evidence: "Phase 8 success criterion 5: 'Concurrent membership, ban, admin and file actions leave every room consistent: no banned user stays a member'"
human_verification:
  - test: "On a fresh docker compose up, as owner alice and member bob in a private room, open the room, click Manage room, walk the five tabs (Members, Admins, Banned users, Invitations, Settings), ban bob, unban him, invite him by username, accept as bob, then switch the room to public and back"
    expected: "Dialog layout follows the wireframe; every action takes effect without a page reload; bob's Private Rooms menu count and page update live; room made private keeps its members"
    why_human: "Visual layout and click-through flow cannot be proved by grep or unit tests"
  - test: "With bob signed in on two browser tabs with the room open, have an admin ban, then remove, then delete a room in turn (through the stack served by nginx)"
    expected: "Both of bob's tabs show the per-cause notice at once, the room leaves his sidebar, messages and file links answer 403 or 404, and he cannot rejoin after a ban"
    why_human: "Live multi-tab behavior through the real nginx and browser; scripts/ws_smoke.py was not executed by this verification"
  - test: "As an admin, open the message menu on another member's message and on the owner's message"
    expected: "A single Delete item appears, the confirm title reads \"Delete <name>'s message?\", the message disappears for everyone"
    why_human: "Menu rendering and confirm wording in a real browser"
---

# Phase 6: Private Rooms and Moderation Verification Report

**Phase Goal:** Room owners and admins run their rooms from menus and the Manage room dialog: private rooms by invitation, settings, admin rights, bans and room deletion, with lost access taking effect everywhere at once
**Verified:** 2026-11-29T00:15:00Z
**Status:** human_needed
**Re-verification:** No, initial verification

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Private room absent from catalog; member invites by username; invitee sees, accepts or declines | VERIFIED | `room_repository._public_matching` filters `visibility == "public"` for list and count. `RoomInvitationService.invite` (room lock, `policy.invite_refusal`, server-side `user_service.get_by_username`, member/ban/duplicate refusals, PK `pk_room_invitations` caught as 409) publishes `invitation.created` to `user:{id}`. `accept` runs `join_write_step` and deletes the invitation in one commit; `decline` deletes and publishes `invitation.deleted`. `GET /invitations/` lists the caller's own. Frontend: `PrivateRoomsPage`, `AppLayout` "Private Rooms (n)", `events.ts` patches the invitations cache. 122 backend phase tests and 45 frontend tests pass. |
| 2 | Admin actions in modal dialogs; Manage room with tabs Members, Admins, Banned users, Invitations, Settings; owner edits name, description, visibility (private keeps members) and deletes the room with messages, files, images | VERIFIED | `ManageRoomDialog.tsx` renders the five tabs (Settings owner-only) inside a Radix Dialog, opened from the right-panel "Manage room" button. `SettingsTab` PUT and DELETE with a confirm dialog. `update_settings` is owner-only, row-locked, never touches `chat_members`, and drops invitations on a switch to public. `delete_write_step` collects blob keys, deletes the chat (FK CASCADE removes rooms, messages, attachments, bans, invitations), then unlinks blobs after commit. `test_room_files` and `test_room_delete` cover rows and blobs. Menu route: documented design decision D-07 (right-panel entry plus tab bar plus message menu) meets UI-07. |
| 3 | Admin grants admin to a member and removes it from another admin, never from the owner | VERIFIED | `change_role` (PATCH members) with `policy.demotion_refusal` ("The owner cannot lose admin rights", "You cannot remove your own admin rights"); `member.updated` published. DB backstop: migration 0008 `fk_rooms_owner_admin (chat_id, owner_id, owner_role)` plus `ck_rooms_owner_role_admin`, tested in `test_repositories/test_room.py`. |
| 4 | Admin deletes any message, removes or bans a member who cannot rejoin, views bans with banner and time, unbans | VERIFIED | `policy.can_delete_message` adds `is_room_admin` (`room_role` joins `Chat.kind == "room"`, so dialogs get no admin branch). `remove_member` writes the `room_bans` row in the same transaction as the membership delete; `policy.join_refusal` and `accept` refuse banned users (403). `list_bans` joins `user` and `banned_by_user`, ordered by `created_at, user_id`, paged by 50 via `PaginatedResponse`. `unban` deletes the ban row (404 when absent). |
| 5 | Removed or banned user loses messages, files, images at once in the UI, direct requests and open connections | VERIFIED | `remove_member` calls `hub.revoke_membership` after commit: unsubscribes sockets before waiting on `user_locks`, sends `membership.revoked` with cause, unsubscribes again. History, send, members, edit, delete, attachment download all gate on `policy.can_read_chat` / `can_post` against the live membership row (no cache). Frontend `events.ts` sets the per-cause notice and `dropChat`. Tests: `test_ban_deletes_the_membership_writes_the_ban_and_cuts_bobs_sockets`, `test_a_user_who_loses_the_room_gets_403_on_its_files_at_once_and_nothing_is_cached`, `test_delete_removes_every_row_and_tells_members_and_invitees` all pass. |

**Score:** 5/5 truths verified, 0 behavior-unverified (state-transition and cleanup truths are covered by passing named tests with live sockets).

### Deferred Items

| # | Item | Addressed In | Evidence |
|---|------|-------------|----------|
| 1 | Two-connection proof that join/accept racing ban/unban cannot leave a user both member and banned (plan truth tagged backstop) | Phase 8 | Phase 8 SC5: "Concurrent membership, ban, admin and file actions leave every room consistent". The row lock (`get_for_update`) is present in join, leave, remove_member, unban, accept and invite. |

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/services/room_moderation.py` | remove_member, change_role, list_bans, unban | VERIFIED | Substantive, wired to `rooms.py` routes and the hub |
| `backend/app/services/room_invitation.py` | invite, accept, decline, list_for_user | VERIFIED | Wired via `rooms.py` and `invitations.py` |
| `backend/app/policy.py` | is_room_admin, removal_refusal, demotion_refusal, invite_refusal, join_refusal | VERIFIED | Asked by every service |
| `backend/migrations/versions/0007_create_room_invitations.py`, `0008_pin_room_owner_admin.py` | Tables and owner pin | VERIFIED | Numbered 0007 and 0008 (plans said 0008 and 0009; Phase 5's attachments took 0009 after the merge, plan said match by name) |
| `frontend/src/rooms/*Tab.tsx`, `ManageRoomDialog.tsx`, `InviteForm.tsx` | Manage room UI | VERIFIED | Imported by `RightPanel.tsx`; use live react-query caches |
| `frontend/src/pages/PrivateRoomsPage.tsx` | Invitations inbox | VERIFIED | Routed, tested |

### Key Link Verification

| From | To | Via | Status |
|------|----|-----|--------|
| `rooms.py` DELETE members | `room_moderation_service.remove_member` | direct call | WIRED |
| `room_moderation.remove_member` | `hub.revoke_membership` | `run_after_commit` after commit | WIRED |
| `room_invitation.accept` | `room_service.join_write_step` | one transaction | WIRED |
| `api.py` | `invitations.router` | include_router | WIRED |
| `ws/events.ts` | chats, members, invitations caches | membership.revoked, member.updated, invitation.*, room.updated | WIRED |
| `RightPanel.tsx` | `ManageRoomDialog`, `InviteForm` | import and render | WIRED |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Phase 6 backend suites (bans, delete, files, invitations, membership, moderation, roles, settings, room and invitation repositories) | `uv run pytest -q` on those 10 files | 122 passed | PASS |
| Manage room and Private Rooms frontend | `npx vitest run src/rooms src/pages/PrivateRoomsPage.test.tsx` | 45 passed | PASS |
| Full suites | Not re-run; orchestrator reports 681 backend and 428 frontend passing | n/a | SKIP |

### Probe Execution

Step 7c: SKIPPED, no probes declared by the plans. `scripts/ws_smoke.py` (lost-access smoke through nginx) was not run here; routed to human verification.

### Requirements Coverage

| Requirement | Source Plans | Status | Evidence |
|-------------|--------------|--------|----------|
| ROOM-05 | 05, 06, 07, 10 | SATISFIED | Catalog filter, join_refusal, accept path |
| ROOM-06 | 02, 05, 06, 10, 11, 12 | SATISFIED | Invite, list, accept, decline |
| ROOM-08 | 07, 09, 12, 13 | SATISFIED | delete_room cascade and blob unlink |
| ROOM-09 | 07, 09 | SATISFIED | update_settings, members untouched |
| MOD-01 | 01, 02, 03, 09 | SATISFIED | fk_rooms_owner_admin, removal and demotion refusals |
| MOD-02 | 03, 08 | SATISFIED | change_role admin |
| MOD-03 | 03, 08, 09 | SATISFIED | demotion_refusal |
| MOD-04 | 03, 11 | SATISFIED | can_delete_message admin branch, MessageRow Delete |
| MOD-05 | 01, 04, 08, 12 | SATISFIED | remove_member plus room_bans |
| MOD-06 | 01, 08 | SATISFIED | cause=banned shares the route |
| MOD-07 | 04, 09, 12 | SATISFIED | list_bans with banned_by_user and created_at |
| MOD-08 | 04, 09, 12 | SATISFIED | unban |
| MOD-09 | 01, 08, 12, 13 | SATISFIED | revoke_membership, live-row policy, tests |
| UI-07 | 08, 09, 10, 11 | SATISFIED | Dialog with five tabs, confirm modals, D-07 |

All 14 phase requirement IDs appear in plan frontmatter and in REQUIREMENTS.md (marked Complete). No orphaned requirements.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `backend/app/services/room_invitation.py` | 64-67 | assert after commit (review WR-01) | Warning | Concurrent decline or delete between commit and re-read can 500 a created invitation |
| `backend/app/services/room.py` | 205-219 | one failing post-commit step skips later steps (review WR-02) | Warning | A failing revoke for one member skips remaining revokes and blob unlink on room delete |
| `backend/app/services/room.py` | 36-67, 199-221 | single-use helpers (review WR-03) | Warning | K008 hygiene only |

No TBD, FIXME or XXX markers in the 52 implementation files. All 10 review findings remain `open` in 06-REVIEW-DISPOSITION.md; none is critical and none breaks a roadmap truth. WR-02 touches MOD-09 only on a hub failure during room delete and should be triaged before release.

### Human Verification Required

1. **Manage room click-through** on a fresh `docker compose up`: all five tabs, ban, unban, invite, accept, visibility switch. Expected: wireframe layout, live updates, members kept.
2. **Lost access in two live tabs** through nginx: ban, removal, room delete. Expected: per-cause notice at once, 403/404 on files and history, no rejoin after ban. `scripts/ws_smoke.py` not run by this verification.
3. **Admin Delete in the message menu** on another member's and the owner's message. Expected: single Delete item, "Delete <name>'s message?" title.

### Gaps Summary

No gaps. Every roadmap success criterion is backed by wired code and passing tests. Remaining items are browser-level checks and the Phase 8 concurrency proof.

---

_Verified: 2026-11-29T00:15:00Z_
_Verifier: Claude (gsd-verifier)_
