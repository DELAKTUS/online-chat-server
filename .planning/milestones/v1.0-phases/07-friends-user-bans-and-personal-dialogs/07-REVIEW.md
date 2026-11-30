---
phase: 07-friends-user-bans-and-personal-dialogs
reviewed: 2026-11-29T01:15:00Z
depth: standard
files_reviewed: 86
files_reviewed_list:
  - backend/app/api/v1/api.py
  - backend/app/api/v1/endpoints/chats.py
  - backend/app/api/v1/endpoints/friend_requests.py
  - backend/app/api/v1/endpoints/friends.py
  - backend/app/api/v1/endpoints/user_bans.py
  - backend/app/models/dm_pair.py
  - backend/app/models/friend_request.py
  - backend/app/models/friendship.py
  - backend/app/models/models.py
  - backend/app/models/user_ban.py
  - backend/app/policy.py
  - backend/app/realtime/presence.py
  - backend/app/realtime/ws.py
  - backend/app/repositories/chat_member.py
  - backend/app/repositories/dm_pair.py
  - backend/app/repositories/friend_request.py
  - backend/app/repositories/friendship.py
  - backend/app/repositories/room_invitation.py
  - backend/app/repositories/user_ban.py
  - backend/app/schemas/chat.py
  - backend/app/schemas/events.py
  - backend/app/schemas/friend_request.py
  - backend/app/schemas/friendship.py
  - backend/app/schemas/user_ban.py
  - backend/app/services/attachment.py
  - backend/app/services/chat.py
  - backend/app/services/friend_request.py
  - backend/app/services/friendship.py
  - backend/app/services/message.py
  - backend/app/services/presence.py
  - backend/app/services/room_invitation.py
  - backend/app/services/user_ban.py
  - backend/migrations/versions/0010_create_friend_requests.py
  - backend/migrations/versions/0011_create_friendships_and_user_bans.py
  - backend/tests/conftest.py
  - backend/tests/test_api/test_chats.py
  - backend/tests/test_api/test_dialogs.py
  - backend/tests/test_api/test_friend_requests.py
  - backend/tests/test_api/test_friends.py
  - backend/tests/test_api/test_messages.py
  - backend/tests/test_api/test_presence.py
  - backend/tests/test_api/test_room_invitations.py
  - backend/tests/test_api/test_room_membership.py
  - backend/tests/test_api/test_user_bans.py
  - backend/tests/test_openapi.py
  - backend/tests/test_policy.py
  - backend/tests/test_realtime/test_typing.py
  - backend/tests/test_repositories/test_chat_member.py
  - backend/tests/test_repositories/test_friendship.py
  - backend/tests/test_schemas/test_friend_request.py
  - backend/tests/test_services/test_friend_request.py
  - backend/tests/test_services/test_friendship.py
  - backend/tests/test_services/test_pair_lock.py
  - backend/tests/test_services/test_user_ban.py
  - frontend/src/App.test.tsx
  - frontend/src/App.tsx
  - frontend/src/chats/unread.test.ts
  - frontend/src/chats/useChats.ts
  - frontend/src/components/AppLayout.test.tsx
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/CreateRoomDialog.tsx
  - frontend/src/components/MemberMenu.test.tsx
  - frontend/src/components/MemberMenu.tsx
  - frontend/src/components/MessageList.tsx
  - frontend/src/components/MessageRow.tsx
  - frontend/src/components/PresenceMarker.tsx
  - frontend/src/components/RightPanel.test.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/components/Sidebar.test.tsx
  - frontend/src/components/Sidebar.tsx
  - frontend/src/contacts/BanUserDialog.tsx
  - frontend/src/contacts/FriendRequestForm.tsx
  - frontend/src/contacts/RemoveFriendDialog.tsx
  - frontend/src/contacts/friendRequests.ts
  - frontend/src/pages/ChatPage.test.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/pages/ContactsPage.test.tsx
  - frontend/src/pages/ContactsPage.tsx
  - frontend/src/rooms/ManageRoomDialog.test.tsx
  - frontend/src/state/chatStore.ts
  - frontend/src/ws/events.test.ts
  - frontend/src/ws/events.ts
  - frontend/src/ws/socket.test.ts
  - frontend/src/ws/socket.ts
  - scripts/explain_plans.py
  - scripts/ws_smoke.py
findings:
  critical: 0
  warning: 5
  info: 6
  total: 11
  necessity: 0
status: issues_found
---

# Phase 7: Code Review Report

**Reviewed:** 2026-11-29T01:15:00Z
**Depth:** standard
**Files Reviewed:** 86
**Status:** issues_found

## Summary

Reviewed the friends, user-ban and personal-dialog backend (endpoints, services, repositories, policy, migrations, WebSocket and presence changes), the matching frontend (contacts page, sidebar, member menu, WS event handling) and the two scripts. No structural findings were supplied. Read the test files for reliability only; the tests are deterministic and falsifiable, apart from the points below.

The pair advisory lock, the claim-by-delete on accept, the freeze-on-unfriend/ban model and the presence hiding are sound. Username normalisation (lowercase) makes the self-friend and self-ban guards correct. The migrations match the models (constraint, index and FK names line up). No security vulnerability or data-loss defect was found. The main gap is that the pair lock serialises ban/accept/unfriend but not message writes, so a ban can be overtaken by an in-flight send. The remaining findings are rule violations, a fragile invariant and UI robustness gaps. No necessity findings were raised.

## Warnings

### WR-01: A message can be committed after the ban/unfriend that should have frozen the dialog

**File:** `backend/app/services/message.py:25-67` (also `edit_message` 93-120, `delete_message` 137-149, `backend/app/services/attachment.py:103-143`), against `backend/app/services/user_ban.py:60-63`
**Issue:** `post_refusal` reads friendship and ban rows in separate autocommitted-snapshot statements, then the send path does `next_seq`, insert and commit. `ban`, `remove` and `accept` hold `pg_advisory_xact_lock(low, high)`, but no message or upload path takes it. Under READ COMMITTED, a send that passed the check at T0 can commit at T2 after the ban committed at T1, leaving a post-ban message from the banned user in the now read-only dialog. The pair lock only protects friendship state against itself, not the "no messages after ban" guarantee. Nothing in the tests covers this ordering.
**Fix:** For `kind == "dm"` chats, take the pair lock in the same transaction before re-checking, then write. For example, in `send`, after the first `post_refusal`, resolve the partner and call `friendship_repository.lock_pair(db, user_a=user.id, user_b=partner_id)`, then re-run `policy.post_refusal` before `next_seq`. Do the same in edit, delete and upload, and add a two-session test like `test_pair_lock.py` that holds a ban commit open while a send runs.

### WR-02: Authorization decisions live in a service and in repository SQL, not in `policy.py`

**File:** `backend/app/services/friend_request.py:129-131`, `backend/app/repositories/friend_request.py:35-54`
**Issue:** "Only the recipient may accept" is decided inline in `accept` (`request.recipient_id != recipient_id`) and again as a `recipient_id` filter inside `claim`. "Only a participant may cancel or decline" is encoded only in the `delete_for_participant` WHERE clause. The architecture rules say every access decision is a function in `app/policy.py` and an inline check is a bug; repositories must not hold business rules. Both paths also fold 403 into 404, so the behaviour is hidden from the policy layer and its tests (`test_policy.py` covers none of them).
**Fix:** Add `policy.can_accept_request(request, user_id)` and `policy.can_delete_request(request, user_id)`, load the row first (`get_loaded`), ask the policy in the service, and keep the repository methods as plain id-scoped deletes. Keep the claim-by-delete for the race.

### WR-03: Friendship-implies-dialog invariant is code-only, and the `assert` turns a violation into a 500 that blocks banning

**File:** `backend/app/services/friendship.py:36`, `backend/app/services/user_ban.py:37`, `backend/app/models/friendship.py`, `backend/app/models/dm_pair.py`
**Issue:** `remove_write_step` and `ban_write_step` do `assert dialog is not None` after deleting the friendship. Nothing in the schema ties a `friendships` row to a `dm_pairs` row; only `accept_write_step` upholds it. If the pair is ever missing (manual repair, import, a future writer), unfriending and, worse, banning that user fail with an unhandled `AssertionError` (500) and roll back, so the ban cannot be made at all. Under `python -O` the assert vanishes and the next line raises `AttributeError`. The project rule is that an invariant is a DB constraint, not only a code check, and asserts are not a runtime guard.
**Fix:** Either enforce the invariant (composite FK `friendships(user_low, user_high)` to `dm_pairs(user_low, user_high)`), or make both steps tolerate a missing dialog: `chat_id = dialog.chat_id if dialog else None`, skip `announce_friendship_ended` when it is `None`, and let the ban proceed.

### WR-04: Friend-request and ban lists have no ORDER BY

**File:** `backend/app/repositories/friend_request.py:16-22`, `backend/app/repositories/user_ban.py:25-31`, `backend/app/api/v1/endpoints/chats.py:21`
**Issue:** `list_for_user` and `list_for_banner` return rows in whatever order Postgres produces. The Contacts page renders them as returned, and the WS handlers append new items at the end, so the order of "Incoming requests", "Outgoing requests" and "Banned users" changes between a cold load, a resync after reconnect and a live update. A new request can also appear above older ones after a refetch.
**Fix:** Add `.order_by(FriendRequest.id)` and `.order_by(UserBan.created_at, UserBan.banned_id)` (newest-last matches the WS append order).

### WR-05: Ban, unfriend and send-request mutations update the UI only through the WebSocket event

**File:** `frontend/src/contacts/BanUserDialog.tsx:13-19`, `frontend/src/contacts/RemoveFriendDialog.tsx:13-21`, `frontend/src/contacts/FriendRequestForm.tsx:13-23`
**Issue:** On success these only close the dialog (or clear the form). The `user-bans`, `chat-list` and `friend-requests` caches change only when the matching `user_ban.created`, `friendship.deleted` or `friend_request.created` event arrives. While the socket is reconnecting (the app has an explicit "Reconnecting…" state) or if the frame is dropped from a full queue, the dialog closes and the page still shows the friend with "Message", no ban row, and no outgoing request. The user retries and gets a 409. Accept, decline and unban already apply the result locally, so this is inconsistent. The cache stays stale until the next reconnect resync.
**Fix:** Apply the result in `onSuccess` the same way `useRequestActions.drop` and `unban` do. For example, ban: `setQueryData(["user-bans"], old => old && [...old.filter(b => b.banned_id !== ban.banned_id), ban])` using the returned `UserBan`. For remove: set `can_post: false` on the dialog's chat. The WS handlers already dedupe, so the double application is safe.

## Info

### IN-01: A refused friend request reveals who banned whom

**File:** `backend/app/services/friend_request.py:54-57`
**Issue:** The 403 "You cannot send a friend request to this user" is returned when either side banned the other, so a banned user learns they are blocked, and the sender cannot tell whether they or the recipient did it. `test_user_bans.py:65-69` pins this behaviour, so it looks deliberate, but it discloses ban status.
**Fix:** If ban status should stay private, return the same response as a normal pending-request success (or a neutral 404) when the recipient has banned the sender, and keep the explicit 403 only for the sender's own ban.

### IN-02: Contact action menu duplicated in Sidebar and MemberMenu

**File:** `frontend/src/components/Sidebar.tsx:47-87`, `frontend/src/components/MemberMenu.tsx:13-80`
**Issue:** Both implement the same Radix dropdown with a `chosen` ref and an `onCloseAutoFocus` hand-off to open a dialog after the menu closes. The two copies already differ slightly (aria-label, trigger styling), and a focus-handling fix has to be made twice.
**Fix:** Extract one `ActionMenu({ trigger, actions })` that owns the `chosen` ref and `onCloseAutoFocus`, and use it in both places.

### IN-03: Ban-by-username field keeps its text after a successful ban

**File:** `frontend/src/pages/ContactsPage.tsx:54-57, 153-165, 187`
**Issue:** `onBanSubmit` only sets `banTarget`. `BanUserDialog` closes via `setBanTarget(null)`, but `banName` is never cleared, so the field still shows the banned name. A second submit shows "You have already banned X".
**Fix:** Clear it when the dialog closes: `onClose={() => { setBanTarget(null); setBanName(""); }}`. This also clears it on cancel, so clear it only on success if you want to keep the text there.

### IN-04: Sidebar shows "No contacts yet" while a search hides existing contacts

**File:** `frontend/src/components/Sidebar.tsx:110-112, 154`
**Issue:** `friends` is derived from the search-filtered `dialogs`, so typing a query that matches no contact shows "No contacts yet" even when the user has friends.
**Fix:** Show "No contacts yet" only when the unfiltered friend list is empty, or use "No matching contacts" while `needle` is set.

### IN-05: DM that disappears from the chat list redirects with a room-worded notice

**File:** `frontend/src/pages/ChatPage.tsx:189-199`
**Issue:** The fallback notice "You no longer have access to this room" is shown for any chat, including a dialog (for example a stale `/chats/:id` link). It also redirects to `/public-rooms`.
**Fix:** Pick the wording from `chat?.kind`, or use "You no longer have access to this conversation" when the kind is not a room.

### IN-06: `explain_plans.py` runs `VACUUM FULL` on whichever database `DATABASE_URL` points at

**File:** `scripts/explain_plans.py:267-288, 344-349`
**Issue:** The only guard is `random_page_cost == 4`, which most Postgres installs satisfy. `VACUUM FULL` takes ACCESS EXCLUSIVE locks on `users`, `chats`, `messages` and the other touched tables, and the seed then inserts 5,000 users (rolled back). Run against a populated dev database it stalls the running app and rewrites the tables.
**Fix:** Refuse to run unless the database is empty (for example `SELECT count(*) FROM users` must be 0) or an explicit `--i-know` flag is given.

---

_Reviewed: 2026-11-29T01:15:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
