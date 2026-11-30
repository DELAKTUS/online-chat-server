---
phase: 03-message-actions-and-history
reviewed: 2026-11-28T03:20:00Z
depth: standard
files_reviewed: 43
files_reviewed_list:
  - backend/app/api/v1/endpoints/messages.py
  - backend/app/core/config.py
  - backend/app/main.py
  - backend/app/models/message.py
  - backend/app/policy.py
  - backend/app/realtime/hub.py
  - backend/app/realtime/ws.py
  - backend/app/repositories/message.py
  - backend/app/schemas/events.py
  - backend/app/schemas/message.py
  - backend/app/services/message.py
  - backend/migrations/versions/0006_add_messages_reply_to_seq.py
  - backend/tests/conftest.py
  - backend/tests/test_api/test_messages.py
  - backend/tests/test_openapi.py
  - backend/tests/test_realtime/test_typing.py
  - backend/tests/test_realtime/test_ws.py
  - backend/tests/test_repositories/test_message.py
  - backend/tests/test_schemas/test_message.py
  - backend/tests/test_services/test_message.py
  - frontend/src/App.test.tsx
  - frontend/src/api/schema.d.ts
  - frontend/src/chats/messages.test.ts
  - frontend/src/chats/messages.ts
  - frontend/src/components/Composer.test.tsx
  - frontend/src/components/Composer.tsx
  - frontend/src/components/ConfirmDialog.tsx
  - frontend/src/components/MessageActionsMenu.tsx
  - frontend/src/components/MessageList.tsx
  - frontend/src/components/MessageRow.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/components/TypingLine.test.tsx
  - frontend/src/components/TypingLine.tsx
  - frontend/src/pages/ChatPage.test.tsx
  - frontend/src/pages/ChatPage.tsx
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
  warning: 4
  info: 5
  total: 9
  necessity: 1
status: issues_found
---

# Phase 3: Code Review Report

**Reviewed:** 2026-11-28T03:20:00Z
**Depth:** standard
**Files Reviewed:** 43
**Status:** issues_found

## Summary

Reviewed the Phase 3 backend (messages endpoint/service/repository, policy, hub, ws typing relay, schemas, migration 0006) and frontend (message list, composer, actions menu, store, socket reconnect, re-read) plus tests and scripts. The core logic is sound: row locks on edit/delete, keyset history, reply quotes in one SELECT, deleted-message tombstones and the held-range re-read all trace correctly against the code. No critical issues found. The main defects are an unbounded server-side throttle map keyed by client-supplied chat ids, a module-level re-read buffer that overlapping reconnects clobber, an ephemeral typing event that can disconnect slow clients, and a stale-closure in the edit save path. The six open Phase 2 info items were not repeated. necessity-review.md was read.

## Warnings

### WR-01: Typing throttle map grows without bound and is written before authorization

**File:** `backend/app/realtime/ws.py:57-64`, `backend/app/realtime/hub.py:52`
**Issue:** `hub.typing_relayed[(user_id, chat_id)] = now` is recorded before the `can_post` check. `chat_id` is any int in 1..2147483647 from the client frame (`TypingTarget`), so one authenticated socket can add an unbounded number of keys by sending frames with distinct chat ids. Nothing ever deletes entries: `Hub.unregister` does not touch the dict, so every (user, chat) pair also lives until process restart. The same loop opens a DB session and runs a membership query for every frame whose chat id is new, because the throttle is keyed per chat and therefore never throttles a chat-id sweep. This is an authenticated memory and DB-load amplification on the single in-memory worker.
**Fix:** Keep the throttle on the connection and authorize from the subscriptions the connection already holds (they are the output of `policy.readable_chat_ids`/`subscribe_user`):
```python
# Connection.__init__
self.typing_sent: dict[int, float] = {}

# ws.py loop
if f"chat:{chat_id}" not in connection.topics:
    continue
last = connection.typing_sent.get(chat_id)
if last is not None and now - last < settings.TYPING_RELAY_INTERVAL_SECONDS:
    continue
connection.typing_sent[chat_id] = now
hub.publish(...)
```
This bounds the map to the chats the user belongs to, frees it on disconnect, removes the per-frame DB session, and lets `Hub.typing_relayed` and its `fresh_hub` reset go. If the policy call must stay, at minimum record the timestamp only after `can_post` passes and delete the user's keys in `Hub.unregister`.

### WR-02: Overlapping re-reads clobber the shared `rereadUpdates` buffer and lose edits

**File:** `frontend/src/chats/messages.ts:12, 114-142`
**Issue:** `rereadUpdates` is a module-level `Map<chatId, Message[]>` holding one buffer per chat. `socket.ts:onopen` starts `resyncMessages` then `rereadMessages` for every active chat on every (re)connect; a flapping connection starts a second re-read for the same chat while the first is still paging. The second call does `rereadUpdates.set(chatId, updates2)`, replacing the first buffer; when the first call finishes, its `finally` runs `rereadUpdates.delete(chatId)`, removing the second call's buffer. From then on `patchMessage` no longer records edits, and the second re-read replays an incomplete list, so an edit that arrives mid-reread can be overwritten by a stale page and the UI keeps the old text until reload. Both calls also write overlapping ranges concurrently.
**Fix:** Allow one re-read per chat at a time. Track the in-flight promise and reuse or skip:
```ts
const rereads = new Map<number, Promise<void>>();
// resyncOpenChats: if (rereads.has(chatId)) skip, otherwise
// rereads.set(chatId, run().finally(() => rereads.delete(chatId)));
```
or have `finally` delete the key only when `rereadUpdates.get(chatId) === updates`.

### WR-03: A dropped typing event closes the client's socket

**File:** `backend/app/realtime/hub.py:83-93`, `backend/app/realtime/ws.py:65-73`
**Issue:** `Hub.publish` treats `asyncio.QueueFull` as fatal for every event type (`close(connection, 1013)`). Phase 3 adds `typing.started`, the only purely ephemeral, loss-tolerant event, to the same queue (maxsize 256). In a busy room (up to 1000 members, one relay per typist per 2 s) a briefly slow reader fills the queue with typing frames and gets disconnected, which triggers the reconnect, resync and held-range re-read on the client, in turn producing more load. Dropping a typing hint costs nothing; dropping a message must still force a resync.
**Fix:** Let publish skip droppable events when the queue is full:
```python
except asyncio.QueueFull:
    if not isinstance(event, TypingStarted):
        self.close(connection, 1013)
```
(or add a `droppable` parameter), and add a test that a full queue plus a typing event leaves the connection open.

### WR-04: Edit save resolves against a stale target and can cancel the user's newer reply/edit; Save is not guarded against double submit

**File:** `frontend/src/pages/ChatPage.tsx:111-120`, `frontend/src/components/Composer.tsx:50-55`
**Issue:** `save` awaits the PATCH and then calls `setTarget(null)` unconditionally. If the user clicks Reply (or Edit) on another message while the request is in flight, the newer target is wiped when the first save resolves. Meanwhile `Composer.send` has no in-flight guard in edit mode, so a double Enter or double click sends two PATCHes (the second is a server-side no-op, but both then call `patchMessage`/`setTarget(null)`). Related: if the message being edited or replied to is deleted (own delete, or a `message.deleted` event), the composer stays in "Editing message"/"Replying to" mode for a row that no longer exists; the user only learns on save ("This message no longer exists") or, for a reply, the sent message is stored with a tombstoned quote.
**Fix:** Capture the target before awaiting and clear only if it is still current, and disable Save while saving:
```ts
const editing = target;
...
setTarget((current) => (current === editing ? null : current));
```
Keep a `saving` flag in `Composer` (disable button, ignore Enter), and clear the target in `removeMessage`'s caller when `target.seq` equals the deleted seq.

## Info

### IN-01: Reply to a deleted message is accepted; the 422 only covers future seqs

**File:** `backend/app/services/message.py:28-32`
**Issue:** The check `reply_to_seq >= seq` rejects only seqs that were never allocated. A seq whose row was deleted passes (migration constraint `reply_to_seq < seq` also allows it), so the message is stored with a quote that is permanently "message deleted", while the error text claims the replied-to message "does not exist". The frontend renders it deliberately, but the server contract is inconsistent with its own error message and the race (user clicks Reply, author deletes, user sends) yields a dangling reply.
**Fix:** Either look the parent up (`message_repository.get` scoped by `chat_id, seq`) and 422 when missing, or document the tombstone behavior and drop the misleading message.

### IN-02: Membership is checked two or three times per edit/delete, and edit/delete policies are identical (necessity)

**File:** `backend/app/services/message.py:63-71, 93-102`, `backend/app/policy.py:20-29`
**Issue:** `edit_message` calls `policy.can_read_chat` and then `policy.can_edit_message`, which calls `can_post`, which calls `can_read_chat` again with the same `(user_id, chat_id)`: two identical `exists` queries in one transaction (the same applies to delete). `can_edit_message` and `can_delete_message` have byte-identical bodies. The first check exists only to choose 403-before-404 for a non-member, but the second is then unreachable as a deciding check for that case. Rests on judgment (policy functions may diverge later). **Category:** necessity
**Fix:** Keep the explicit membership check in the service and make the policies only compare `author_id == user_id`, or drop the early `can_read_chat` and let `can_edit_message` decide (404 vs 403 ordering then changes for non-members). Merge the two identical policies until their rules differ (K010).

### IN-03: Typing entries are only pruned while the chat's `TypingLine` is mounted

**File:** `frontend/src/components/TypingLine.tsx:14-22`, `frontend/src/state/chatStore.ts:95-101`
**Issue:** `pruneTyping` runs on a 1 s interval only for the mounted chat. Typists noted for other chats (and for a chat after `membership.revoked`) are never pruned. Returning to a chat renders the expired names ("X is typing…") for up to one second before the first tick, and an entry for a revoked chat lives forever.
**Fix:** Call `pruneTyping(chatId, Date.now())` at the start of the effect (before `setInterval`) and clear `typing[chatId]` in the `membership.revoked` branch.

### IN-04: `deleted` tombstone list is never cleared and is scanned linearly

**File:** `frontend/src/state/chatStore.ts:62-68`, `frontend/src/chats/messages.ts:37-38, 51, 122-124`
**Issue:** `markDeleted` appends every deleted seq for the session and nothing resets it on `membership.revoked`/leave (`removeQueries` clears the cache but not `deleted`, `pending`, `arrivals`). Each merge does `gone.includes` per message, so cost grows with deletions seen. Seqs are never reused so correctness holds, but the state is leaked and the stale `pending` failed rows would reappear if the user rejoins the room.
**Fix:** Store `deleted` as `Set<number>` per chat (or only keep seqs still relevant to an in-flight fetch) and clear `deleted`, `pending`, `arrivals` and `typing` for the chat in the `membership.revoked` handler and in `LeaveRoom.onSuccess`.

### IN-05: `fetchMessagePage` and the delete mutation test `error` for truthiness

**File:** `frontend/src/chats/messages.ts:87-91`, `frontend/src/pages/ChatPage.tsx:56-59, 113-117`
**Issue:** openapi-fetch returns the raw response text as `error` for a non-2xx response, which is the empty string for an empty body (some proxy or 5xx responses). `if (error)` is then false, `data` is `undefined`, and callers crash on `page.items`/`data` (TypeError) instead of surfacing an `HttpError`; the DELETE path would show success and drop the message locally while it still exists on the server.
**Fix:** Test `!response.ok` instead of `error`.

---

_Reviewed: 2026-11-28T03:20:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
