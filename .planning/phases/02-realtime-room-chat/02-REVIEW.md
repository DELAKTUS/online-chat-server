---
phase: 02-realtime-room-chat
reviewed: 2026-11-28T00:00:00Z
depth: standard
files_reviewed: 89
files_reviewed_list:
  - backend/app/api/v1/api.py
  - backend/app/api/v1/endpoints/chats.py
  - backend/app/api/v1/endpoints/messages.py
  - backend/app/api/v1/endpoints/rooms.py
  - backend/app/api/v1/endpoints/sessions.py
  - backend/app/main.py
  - backend/app/models/chat.py
  - backend/app/models/chat_member.py
  - backend/app/models/message.py
  - backend/app/models/models.py
  - backend/app/models/room.py
  - backend/app/models/room_ban.py
  - backend/app/policy.py
  - backend/app/realtime/__init__.py
  - backend/app/realtime/hub.py
  - backend/app/realtime/ws.py
  - backend/app/repositories/chat.py
  - backend/app/repositories/chat_member.py
  - backend/app/repositories/message.py
  - backend/app/repositories/room.py
  - backend/app/repositories/room_ban.py
  - backend/app/repositories/user_session.py
  - backend/app/schemas/chat.py
  - backend/app/schemas/events.py
  - backend/app/schemas/member.py
  - backend/app/schemas/message.py
  - backend/app/schemas/room.py
  - backend/app/schemas/user.py
  - backend/app/services/auth.py
  - backend/app/services/chat.py
  - backend/app/services/message.py
  - backend/app/services/room.py
  - backend/app/services/session.py
  - backend/migrations/versions/0004_create_chats.py
  - backend/migrations/versions/0005_create_rooms.py
  - backend/tests/conftest.py
  - backend/tests/test_api/test_auth.py
  - backend/tests/test_api/test_chats.py
  - backend/tests/test_api/test_messages.py
  - backend/tests/test_api/test_password_reset.py
  - backend/tests/test_api/test_room_membership.py
  - backend/tests/test_api/test_rooms.py
  - backend/tests/test_api/test_sessions.py
  - backend/tests/test_openapi.py
  - backend/tests/test_policy.py
  - backend/tests/test_realtime/__init__.py
  - backend/tests/test_realtime/test_hub.py
  - backend/tests/test_realtime/test_ws.py
  - backend/tests/test_services/test_message.py
  - docker-compose.yml
  - frontend/biome.json
  - frontend/nginx.conf
  - frontend/package-lock.json
  - frontend/package.json
  - frontend/src/App.test.tsx
  - frontend/src/App.tsx
  - frontend/src/api/schema.d.ts
  - frontend/src/chats/messages.ts
  - frontend/src/chats/useChats.ts
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/Composer.test.tsx
  - frontend/src/components/Composer.tsx
  - frontend/src/components/CreateRoomDialog.test.tsx
  - frontend/src/components/CreateRoomDialog.tsx
  - frontend/src/components/MessageList.tsx
  - frontend/src/components/MessageRow.tsx
  - frontend/src/components/RightPanel.test.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/components/Sidebar.test.tsx
  - frontend/src/components/Sidebar.tsx
  - frontend/src/index.css
  - frontend/src/pages/ChatPage.test.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/pages/LandingRedirect.tsx
  - frontend/src/pages/PlaceholderPage.tsx
  - frontend/src/pages/ProfilePage.test.tsx
  - frontend/src/pages/ProfilePage.tsx
  - frontend/src/pages/PublicRoomsPage.test.tsx
  - frontend/src/pages/PublicRoomsPage.tsx
  - frontend/src/pages/SessionsPage.test.tsx
  - frontend/src/pages/SessionsPage.tsx
  - frontend/src/state/chatStore.ts
  - frontend/src/test-setup.ts
  - frontend/src/ws/events.test.ts
  - frontend/src/ws/events.ts
  - frontend/src/ws/socket.test.ts
  - frontend/src/ws/socket.ts
  - scripts/explain_plans.py
  - scripts/ws_smoke.py
findings:
  critical: 0
  warning: 0
  info: 6
  total: 6
  necessity: 2
status: issues_found
---

# Phase 02: Code Review Report

**Reviewed:** 2026-11-28
**Depth:** standard
**Files Reviewed:** 89
**Status:** issues_found

## Summary

Re-review (iteration 2) after commits 6a9b370, 7b30fe4, 2098f23, 544a961, 9476095. Each fix was traced against the code and its test.

- CR-01 resolved: `call_later` timer in `ws.py` closes the connection through `hub.close(connection, 4401)` at session expiry. `hub.close` is synchronous, so `call_later` is valid. The timer is created right before the `try` with no await in between, and cancelled in `finally` on every exit path. The new test (0.5 s expiry, expects code 4401) fails if the timer is removed. Sessions have fixed expiry (no sliding refresh), so the timer cannot close a still-valid session. Clock skew between app and DB moves the close by at most the skew.
- WR-01 resolved (ruled alternative): `stopSocket()` stays first; `onError` restarts via `startSocket`. If the logout actually succeeded server-side and only the response was lost, the new handshake is refused, the client retries, gets 401 from `/users/me` and ends the session cleanly.
- WR-02 resolved: `dropOtherUsersData` resets the store; its only callers are `useLogin` and sign-out. `/login` redirects when signed in, so the reset cannot hit a live socket's `status`.
- WR-03 resolved: `resetQueries` refetches the observed query from scratch; the test observes the query and fails if the catch is a no-op. A 403/404 on the refetch flows into the existing `lostAccess` redirect.
- WR-04 resolved (ruled alternative): the only source of a 409 on message send is `uq_messages_client_msg` (`services/message.py:34-38`), so dropping the pending row after the resync is sound. A failing resync still lands in the `catch` and marks the row failed, and a retry repeats the 409 path.

No new Critical or Warning defect found in the fix commits or the rest of the scope. The six Info findings from the previous pass still stand (Info is out of fix scope). `necessity-review.md` was read earlier; two of the Info items are necessity findings. No structural-findings block was supplied.

## Info

### IN-01: Scaffolding with no reader or writer in this phase

**File:** `backend/app/policy.py:20-29`, `backend/app/repositories/room_ban.py`, `backend/app/models/chat_member.py:29`, `backend/app/models/message.py:38`, `backend/app/schemas/chat.py:8-10`
**Category:** necessity
**Issue:** `room_bans` is read in `join_refusal` and the catalog (`is_banned`) but nothing in `backend/app` ever inserts a ban (grep: no `room_ban_repository.create`), so the branch and the UI "You are banned" state cannot occur in this stack today. `last_read_seq` is written at join and never read; `edited_at` is never written or read; `ChatKind.dm` and the `'dm'` check have no producer, and `list_chats_for_user` inner-joins `Room`, so a dm chat would be silently excluded from the list. Judgment: these are planned for later phases, so this is generality without instantiation, not a defect.
**Fix:** Either defer the unused columns/branches to the phase that needs them or note the planned phase in the plan; at minimum make `ChatListItem.room` optional before dm chats exist.

### IN-02: Redundant guards and wrappers

**File:** `backend/app/realtime/ws.py:27`, `backend/app/policy.py:16-17`
**Category:** necessity
**Issue:** `session is None or token is None`: `session` is non-None only when `token` is truthy (line 26), so `token is None` exists only to appease the type checker. `can_post` is a one-line alias of `can_read_chat` with no divergent rule yet.
**Fix:** Narrow with a local `if not token: close` before resolving; inline `can_read_chat` until posting gets its own rule.

### IN-03: Account deletion will be blocked by room ownership

**File:** `backend/migrations/versions/0005_create_rooms.py:21,27-31`
**Issue:** `rooms.owner_id` references `users.id` and the composite `fk_rooms_owner_member` references `chat_members` with no `ondelete`, while `chat_members.user_id` cascades. Deleting a user who owns a room would fail with an FK violation (and cascading `rooms` alone would leave the chat, members and messages orphaned). K035 asks for the deletion behavior to be decided with the schema.
**Fix:** Decide ownership-deletion semantics now (delete the room's chat, which cascades) and encode it before delete-account ships.

### IN-04: Unordered list queries

**File:** `backend/app/repositories/chat_member.py:21-31,33-48`
**Issue:** `list_chats_for_user` and `list_members` have no `ORDER BY`; row order is undefined. The client happens to sort, but the API contract and tests may depend on insertion order. Both also return bare lists while the service rules prescribe `PaginatedResponse` for offset lists (rooms are up to 1000 members).
**Fix:** Add `.order_by(...)` (chat id / username) and decide explicitly whether these two endpoints are exempt from the envelope.

### IN-05: `removePending` allocates on every event

**File:** `frontend/src/state/chatStore.ts:40-48`, `frontend/src/chats/messages.ts:38-41`
**Issue:** `mergeIntoCache` always calls `removePending`, which always writes a fresh `pending` object and a new filtered array, even when `clientMsgIds` is empty or matches nothing. Every incoming message for a chat therefore changes the reference `MessageList` selects and recomputes its row memo.
**Fix:** Return the same state when nothing matched (`if (!ids.length) return` / skip `set` when the filtered length is unchanged).

### IN-06: Authenticated client frames are unbounded and private-room existence is distinguishable

**File:** `backend/app/realtime/ws.py:42-43`, `backend/app/services/room.py:74-76`, `docker-compose.yml:25`
**Issue:** The receive loop discards client frames but uvicorn still buffers each up to the default 16 MB `--ws-max-size`; a signed-in client can send large frames continuously. Separately, joining a private room returns 403 "joined only by invitation" while a missing room returns 404, so private room ids can be enumerated.
**Fix:** Add `--ws-max-size 65536` to the uvicorn command; return 404 for private rooms the user cannot see.

---

_Reviewed: 2026-11-28_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
