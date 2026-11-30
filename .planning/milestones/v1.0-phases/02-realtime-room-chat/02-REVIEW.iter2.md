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
  critical: 1
  warning: 4
  info: 6
  total: 11
  necessity: 2
status: issues_found
---

# Phase 02: Code Review Report

**Reviewed:** 2026-11-28
**Depth:** standard
**Files Reviewed:** 89
**Status:** issues_found

## Summary

Reviewed the realtime room-chat backend (hub, WebSocket endpoint, message/room/chat services, repositories, migrations), the React client (socket, cache patching, chat UI) and the smoke/EXPLAIN scripts. The core design holds up: per-chat `seq` allocation under a row lock, seq-keyed cache merge, handshake/revoke ordering through the per-user lock, Origin check with nginx `$http_host`, and post-commit publish via `run_after_commit`. No structural-findings block was supplied and no necessity reference problems occurred (reference was read). `necessity-review.md` was read; two necessity findings are included (Info, judgment-based).

Main concerns: a WebSocket stays authorized after its session expires; the sign-out flow and the client store leak state across users; failed catch-up after reconnect leaves a permanent hole in a chat's message list.

## Critical Issues

### CR-01: WebSocket stays authorized after the session expires

**File:** `backend/app/realtime/ws.py:24-47` (also `backend/app/services/auth.py:120`)
**Issue:** The session cookie is resolved once at handshake (`expires_at > now()`). Nothing re-checks expiry afterwards. Sockets are closed only on logout, session deletion and password reset. A session with `SESSION_SHORT_HOURS` lifetime (or a stolen/forgotten one) keeps receiving every `message.created`, `member.*` event of all its rooms for as long as the TCP connection lives. REST calls on the same session return 401, so the two channels disagree on who is authenticated. `delete_expired_by_user` at login deletes expired rows without closing their sockets either. The frontend keeps the socket alive indefinitely (it only re-checks `/users/me` when reconnecting).
**Fix:** Record `expires_at` on `Connection` and close with 4401 when it passes, for example in `ws.py` after resolving the session:
```python
connection = Connection(websocket, user_id=session.user_id, session_id=session.id)
delay = (session.expires_at - datetime.now(UTC)).total_seconds()
expiry = asyncio.get_running_loop().call_later(max(delay, 0), hub.close, connection, 4401)
...
finally:
    expiry.cancel()
```
Add a test that a connection whose session is expired is closed with 4401.

## Warnings

### WR-01: Sign-out stops the socket before the logout request succeeds

**File:** `frontend/src/components/AppLayout.tsx:21-25`
**Issue:** `mutationFn` calls `stopSocket()` first, then `POST /auth/logout`. If the request fails (network error, 5xx), the user stays signed in with no socket, `session` is null in `socket.ts`, and the effect that calls `startSocket` depends only on `[queryClient, meId]`, so it never restarts. Live delivery silently stops until a full reload; the status banner stays at its last value.
**Fix:** Stop the socket in `onSuccess` (or `onSettled` only on success), after the logout call returns without error:
```ts
mutationFn: async () => { const { error } = await client.POST("/api/v1/auth/logout"); if (error) throw error; },
onSuccess: () => { stopSocket(); dropOtherUsersData(queryClient); ... }
```

### WR-02: Client store survives sign-out; the next user inherits another user's unsent messages

**File:** `frontend/src/state/chatStore.ts:20-49`, `frontend/src/auth/useMe.ts:4-6`, `frontend/src/components/AppLayout.tsx:26-29`
**Issue:** `dropOtherUsersData` clears only the React Query cache. The zustand store (`pending`, `revoked`, `status`) is never reset. On sign-out followed by sign-in as another user without a page reload, `pending[chatId]` still holds user A's failed or in-flight messages. If the new user opens the same chat id, MessageRow shows them as "You: ... Not sent" with a Retry button that posts A's text as the new user. `revoked[chatId]` also persists and is never cleared on rejoin, so a later redirect for the same chat shows a stale "You left #name" notice.
**Fix:** Add a `reset` action (`set(initialState)`) and call it from `dropOtherUsersData`/sign-out; clear `revoked[chatId]` when the chat reappears in the chat list.

### WR-03: Failed catch-up after reconnect is swallowed and the gap never heals

**File:** `frontend/src/ws/socket.ts:37`, `frontend/src/chats/messages.ts:55-67`
**Issue:** `resyncMessages(...).catch(() => undefined)` discards any error (network blip right after reconnect, 5xx). Live events then keep appending newer messages to the cache. The next resync asks for `after_seq = items.at(-1).seq`, i.e. the newest cached message, so the messages missed in between are never requested again. The list silently has a hole until the query is garbage collected.
**Fix:** On resync failure drop the chat's cache so it refetches from scratch (`queryClient.removeQueries({ queryKey: messagesKey(chatId), exact: true })`), or retry the resync with backoff; do not leave a partially merged cache.

### WR-04: Duplicate-send recovery can leave a message stuck in "sending"

**File:** `frontend/src/pages/ChatPage.tsx:63`, `backend/app/services/message.py:34-38`
**Issue:** A repeated `client_msg_id` returns 409 instead of the stored message. The client recovers only through `resyncMessages`, which returns immediately when the chat has no cache (`if (!cache) return`, e.g. removed by a membership event or GC while the request was in flight) and otherwise depends on the stored message appearing in the resync window. In those cases the pending row stays "sending" forever with no retry.
**Fix:** Make the endpoint idempotent: on `uq_messages_client_msg` violation, roll back, load the existing row by `(chat_id, author_id, client_msg_id)` and return it with 200/201, so `post()` reconciles it through the normal `data` branch and the 409 branch can be deleted.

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
