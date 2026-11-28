# Phase 4: Presence and Unread Indicators - Pattern Map

**Mapped:** 2026-11-28
**Files analyzed:** 22
**Analogs found:** 21 / 22

All analog paths are git-tracked. RESEARCH.md guessed frontend paths `realtime/`, `chat/`; the real dirs are `frontend/src/ws/`, `frontend/src/state/`, `frontend/src/chats/`. Use the real ones.

Facts already in the repo (do not redo):
- `docker-compose.yml:23` already passes `--ws-ping-interval 20 --ws-ping-timeout 20` (D-06 done). `frontend/nginx.conf:20-21` `/ws` timeouts are 3600s (fine).
- `chat_members.last_read_seq` exists (`backend/app/models/chat_member.py:29`), and `services/room.py:83` already sets it to `last_seq` on join (D-22). No migration needed for the cursor. Add one only if the unread index is missing (check `messages` index on `(chat_id, seq)`).
- `ws.py` receive loop currently only parses `Typing`; `client_message_adapter` is a one-member discriminated union (`schemas/events.py:87`).

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|---|---|---|---|---|
| `backend/app/realtime/presence.py` (new) | service (in-memory tracker) | event-driven | `backend/app/realtime/hub.py` | role-match |
| `backend/app/realtime/ws.py` (mod) | endpoint | event-driven | itself, typing branch lines 49-76 | exact |
| `backend/app/realtime/hub.py` (mod) | hub | pub-sub | itself (`publish`, `revoke_membership`) | exact |
| `backend/app/core/lifespan.py` (mod) | config/worker | batch | no analog (empty `yield`); skill "Lifespan and workers" | none |
| `backend/app/core/config.py` (mod) | config | - | `TYPING_RELAY_INTERVAL_SECONDS` line 36 | exact |
| `backend/app/schemas/events.py` (mod) | schema | pub-sub | itself (`TypingStarted`, `Typing`) | exact |
| `backend/app/schemas/presence.py` (new) | schema | request-response | `backend/app/schemas/chat.py` | exact |
| `backend/app/schemas/chat.py` (mod: unread fields) | schema | CRUD | itself `ChatListItem` | exact |
| `backend/app/repositories/chat_member.py` (mod: cursor, count, LATERAL list) | repository | CRUD | itself `list_chats_for_user`, `count_by_chats` | exact |
| `backend/app/services/chat.py` (mod: `mark_read`, unread list) | service | CRUD + publish | `backend/app/services/message.py` `delete_message` 91-113 | role-match |
| `backend/app/services/presence.py` (new) | service | request-response | `backend/app/services/chat.py` | role-match |
| `backend/app/api/v1/endpoints/presence.py` (new) + `api/v1/api.py` | route | request-response | `backend/app/api/v1/endpoints/chats.py` | exact |
| `backend/app/policy.py` (mod: presence audience) | policy | request-response | itself `readable_chat_ids` | exact |
| backend tests (`test_realtime/test_presence.py`, `test_ws.py`, `test_api/test_presence.py`, `test_services`/`test_repositories` unread) | test | event-driven | `backend/tests/test_realtime/test_ws.py`, `test_typing.py` | exact |
| `frontend/src/ws/activity.ts` (new) | utility | event-driven | `frontend/src/ws/socket.ts` (`sendTyping`, listeners) | role-match |
| `frontend/src/ws/socket.ts` (mod: send activity/read on open, snapshot fetch) | service | event-driven | itself | exact |
| `frontend/src/ws/events.ts` (mod: presence/read events) | handler | event-driven | itself | exact |
| `frontend/src/state/presenceStore.ts` (new) | store | pub-sub | `frontend/src/state/chatStore.ts` | exact |
| `frontend/src/chats/unread.ts` (new) | utility | transform | `frontend/src/chats/messages.ts` cache patchers | role-match |
| `frontend/src/components/PresenceMarker.tsx` (new) | component | transform | `MemberRow` in `RightPanel.tsx:18-23` | role-match |
| `frontend/src/components/RightPanel.tsx`, `Sidebar.tsx`, `AppLayout.tsx` (mod) | component | request-response | themselves | exact |
| frontend tests | test | - | `frontend/src/state/chatStore.test.ts`, `ws/events.test.ts`, `RightPanel.test.tsx` | exact |

## Pattern Assignments

### `backend/app/realtime/presence.py` (service, event-driven)

**Analog:** `backend/app/realtime/hub.py` (plain class + module singleton, no DB, logger, `asyncio` primitives).

Singleton shape (hub.py 129):
```python
hub = Hub()
```
Copy: `presence = PresenceTracker(...)` module singleton. Use RESEARCH.md Pattern 1 sketch (`status`, `_emit_if_changed`, `activity`, `closed`, `sweep`) verbatim; it was run with a fake clock. Take the clock as an injectable `now` for tests.

Publish a union of topics through the existing `hub.publish(topic, event, exclude_user_id=..., droppable=...)` (hub.py 83-99). Dedupe sockets across topics: `publish` is per-topic, so collect target connections once or add a `publish_union` beside it that serialises once via `server_event_adapter.dump_json` (hub.py 91) and uses the same `put_nowait`/`QueueFull -> self.close(connection, 1013)` body (hub.py 95-99). Presence events are `droppable=True` is wrong for correctness (snapshot recovers, D-08) but a full queue already closes with 1013; keep default non-droppable like message events unless planner decides otherwise.

Sweep task: hub already tracks tasks in sets with done-callbacks (hub.py 107-109):
```python
task = asyncio.create_task(connection.send_close(code))
self.closers.add(task)
task.add_done_callback(self.closers.discard)
```

### `backend/app/realtime/ws.py` (endpoint, event-driven)

**Analog:** itself. Register/subscribe under the user lock (lines 39-46), `accept`, then loop (49-76). Add `presence.opened(connection)` after `hub.subscribe` loop and after accept (D-44: after every topic subscribed) and `presence.closed(connection)` in `finally` (lines 77-81):
```python
finally:
    expiry.cancel()
    hub.unregister(connection)
    if connection.writer:
        connection.writer.cancel()
```
Capture `connection.topics` BEFORE `hub.unregister` (it clears them, hub.py 76-78), because the grace timer needs them (`last_topics`).

Parse/dispatch pattern (lines 52-56): replace the hard-coded `.typing.chat_id` with a dispatch on the union member:
```python
try:
    chat_id = client_message_adapter.validate_json(frame["text"]).typing.chat_id
except ValidationError:
    logger.debug("Ignored client frame")
    continue
```
Becomes `message = client_message_adapter.validate_json(...)`, then `match message: case Activity(): ...; case Read(): ...; case Typing(): <existing 57-76 body>`. Keep ignore-on-ValidationError. Short DB units: `async with SessionLocal() as db:` per read (lines 64-66), never held for the socket.

Membership guard before acting on a chat id (line 57): `if f"chat:{chat_id}" not in connection.topics: continue` -> reuse for `read`.

### `backend/app/schemas/events.py` (schema)

**Analog:** itself. Event with resource key (lines 54-62):
```python
class TypingSignal(BaseModel):
    chat_id: int
    user_id: int
    username: str

class TypingStarted(BaseModel):
    type: Literal["typing.started"] = "typing.started"
    typing: TypingSignal
```
Add `PresenceChanged` (`type="presence.changed"`, `presence: UserPresence`) and `ReadStateUpdated` (`type="read_state.updated"`, `read_state: {chat_id, last_read_seq, unread_count}`); append both to `ServerEvent` union (65-74). Client side (78-88): bounded input like `TypingTarget` (`Field(ge=1, le=2147483647)`); add `Activity{type: Literal["activity"], activity: ActivityBody{idle_ms: int = Field(ge=0)}}` (server clamps to 61000) and `Read{type, read: {chat_id, seq}}`; widen `ClientMessage = Annotated[Typing | Activity | Read, Field(discriminator="type")]`. Frontend types are generated from the `app.openapi` override; check `backend/tests/test_openapi.py` and regenerate `frontend/src/api/schema.d.ts`.

### `backend/app/schemas/presence.py` (schema)

**Analog:** `backend/app/schemas/chat.py` (StrEnum + BaseModel).
```python
class ChatKind(StrEnum):
    room = "room"
    dm = "dm"
```
Copy as `PresenceStatus(StrEnum)` with values `online`, `afk`, `offline`; `UserPresence(BaseModel): user_id: int; status: PresenceStatus`.

### Chat list unread fields: `schemas/chat.py`, `repositories/chat_member.py`, `endpoints/chats.py`

**Analog:** `list_chats_for_user` (repo 21-31) and endpoint (chats.py 15-26).
```python
stmt = (
    select(Chat, Room)
    .join(ChatMember, ChatMember.chat_id == Chat.id)
    .join(Room, Room.chat_id == Chat.id)
    .where(ChatMember.user_id == user_id)
    .options(joinedload(Room.owner))
)
return [(chat, room) for chat, room in await db.execute(stmt)]
```
Extend with `ChatMember.last_read_seq` and a capped LATERAL/grouped count (`messages` where `chat_id` = member chat, `seq > last_read_seq`, `author_id IS DISTINCT FROM :user_id`, `LIMIT 100`) in the same statement (K029, one query per list; D-20 needs `IS DISTINCT FROM`, not `!=`). Return type becomes a row/tuple with the extra columns; endpoint builds `ChatListItem(..., unread_count=..., last_read_seq=...)`. Run `EXPLAIN (ANALYZE, BUFFERS)` per the skill.

`advance_read_cursor`: separate UPDATE ... `GREATEST(last_read_seq, :seq)` capped by `LEAST(..., chat last_seq)` RETURNING, then a second statement for the count (K023). Style: keyword-only args after `db` (repo lines 17, 33, 54). Repos flush, never commit.

### `backend/app/services/chat.py` `mark_read` (service, CRUD + publish)

**Analog:** `backend/app/services/message.py` `delete_message` (91-113):
```python
if not await policy.can_read_chat(db, user_id=user.id, chat_id=chat_id):
    raise HTTPException(status_code=403, ...)
...
await db.commit()

async def publish() -> None:
    hub.publish(f"chat:{chat_id}", MessageDeleted(...))

await run_after_commit(publish)
```
Copy: policy check, repo write, `commit`, then `run_after_commit` publishing `ReadStateUpdated` to `f"user:{user_id}"` (the per-user topic every socket joins, hub.py 60). From the WS handler there is no `HTTPException`; call the service in a `SessionLocal()` unit and swallow policy denial (ignore frame). Imports: `from app.realtime.hub import hub, run_after_commit` (as message.py does).

### `backend/app/services/presence.py` + `endpoints/presence.py` (GET /presence)

**Analog:** `services/chat.py` + `endpoints/chats.py`:
```python
router = APIRouter()

@router.get("/{chat_id}/members", response_model=list[Member])
async def list_members(chat_id: RowId, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    rows = await chat_service.list_members(db, chat_id=chat_id, user=user)
```
Route-thin, `response_model=list[UserPresence]`, `current_user` dependency, service asks `policy` for the caller's audience (chat ids via `policy.readable_chat_ids`, policy.py 8-9; Phase 7 extends it for friends/bans), then reads `presence.published`. Register the router in `backend/app/api/v1/api.py` (prefix set there once; check existing includes).

### `backend/app/core/config.py`

**Analog:** line 36 `TYPING_RELAY_INTERVAL_SECONDS: float = 2.0`. Add typed fields with defaults: `PRESENCE_IDLE_SECONDS: int = 60`, `PRESENCE_SWEEP_SECONDS`, `PRESENCE_OFFLINE_GRACE_SECONDS`, `PRESENCE_FIRST_ACTIVITY_SECONDS`. No literals at call sites. Derive max idle as idle + 1.

### `backend/app/core/lifespan.py`

Current file (1-9) is a bare `yield`. Add a named sweep task started before `yield`, cancelled and awaited after (skill "Lifespan and workers"). No in-repo analog for a worker; follow `.claude/skills/building-fastapi-services/SKILL.md`.

### Backend tests

**Analog:** `backend/tests/test_realtime/test_ws.py` (uses `ws_connect` fixture from `conftest.py:200-211`, `AsgiSocket.recv()`, `hub.topics`, `chat_member_repository.create(...)`, `await db.commit()`):
```python
socket = await ws_connect(bob_client.cookies["session"])
assert (await socket.recv())["type"] == "websocket.accept"
...
assert json.loads((await socket.recv())["text"]) == {...}
await socket.disconnect()
```
Publish-after-commit spy test (test_ws.py 198-227) is the template for the `read` publish ordering. Tracker unit tests use the fake clock (no sockets). Check `test_typing.py` for sending client frames.

### Frontend: `ws/activity.ts`, `ws/socket.ts`, `ws/events.ts`

**Analog socket.ts:** module singleton with add/remove of window listeners in `startSocket`/`stopSocket` (84-92, 103-114) and typed frame send (94-101):
```ts
export function sendTyping(chatId: number) {
  if (socket?.readyState !== WebSocket.OPEN) return;
  const frame: components["schemas"]["ClientMessage"] = { type: "typing", typing: { chat_id: chatId } };
  socket.send(JSON.stringify(frame));
}
```
Copy for `sendActivity`/`sendRead`. `ws.onopen` (58-62) is where to send the first activity (D-03), fetch the presence snapshot (D-08) and call `resyncOpenChats`. Attach `activity.ts` listeners from `startSocket` and detach in `stopSocket` (StrictMode safe, not component effects). RESEARCH.md Pattern 2 has the throttle code. Note existing `onVisible` (22-24) already reacts to `visibilitychange`; reuse that pattern.

**Analog events.ts:** `switch (event.type)` with a case per event (11-56). Add `presence.changed` (write to presence store) and `read_state.updated` (patch `["chat-list"]` entry). Extend `message.created` (12-17) to bump `unread_count` for non-open chats when author is not viewer, `message.deleted` (26-28) per D-27, `membership.revoked` already filters chat-list (49-51). Cache patch idiom:
```ts
queryClient.setQueryData<ChatList>(["chat-list"], (old) => old?.filter((chat) => chat.chat_id !== chatId));
```

### `frontend/src/state/presenceStore.ts`

**Analog:** `chatStore.ts` (zustand `create<T>()((set) => ({...}))`, record keyed by id, immutable spread, return `state` when unchanged):
```ts
markDeleted: (chatId, seq) =>
  set((state) => state.deleted[chatId]?.includes(seq) ? state : { deleted: { ...state.deleted, [chatId]: [...] } }),
```
Store `byUser: Record<number, PresenceStatus>`, `applySnapshot` (replace, then replay buffered events), `apply(event)`. Components subscribe by selector so a 1000-member list does not re-render on every change.

### `frontend/src/components/RightPanel.tsx`, `PresenceMarker.tsx`

**Analog:** `RightPanel.tsx` `byUsername` (15-16), `MemberRow` (18-23), Members Virtuoso (117-125):
```tsx
const byUsername = (a: Member, b: Member) => a.username.localeCompare(b.username, undefined, { sensitivity: "base" });
const MemberRow = ({ member }: { member: Member }) => (
  <div className="flex gap-1"><span className="w-3" aria-hidden="true" />{member.username}</div>
);
...
<Virtuoso data={sorted} computeItemKey={(_, member) => member.user_id} itemContent={(_, member) => <MemberRow member={member} />} />
```
The `w-3` aria-hidden span is the placeholder for the glyph: replace with `<PresenceMarker>` (glyph `aria-hidden`, status word as sr-only text, visible suffix for AFK/offline; D-11). Sort by status rank, then `byUsername` (D-12), recomputed from the presence store with `useMemo`. Keep `computeItemKey` on `user_id` (D-13). Add Admins section (owner + admin) and Owner line using chat-list `room.owner`.

### `Sidebar.tsx`, `AppLayout.tsx`

Sidebar room rows are `NavLink` lines after line 60: append `({count})` / `(99+)` from the chat-list item via a `formatCount` in `chats/unread.ts`; collapsed groups must still list rooms with unread (S-17), so extend the `rooms(group)` filter near the `shownOpen` logic. AppLayout: add a `useEffect` setting `document.title` from the summed chat-list counts, next to the existing `startSocket` effect (17-19).

## Shared Patterns

### Publish after commit, never fail the request
**Source:** `backend/app/realtime/hub.py:132-137`
```python
async def run_after_commit(work: AfterCommit) -> None:
    try:
        await work()
    except Exception:
        logger.warning("Post-commit step failed", exc_info=True)
```
**Apply to:** `mark_read`, any join/leave path that touches presence.

### Authorization through policy
**Source:** `backend/app/policy.py` (`readable_chat_ids`, `can_read_chat`). **Apply to:** `read` frames, presence snapshot and audience. No inline checks.

### Short DB unit in WebSocket code
**Source:** `ws.py:64-66` `async with SessionLocal() as db:`. **Apply to:** `read` handling. Never keep a session for the socket.

### Settings, not literals
**Source:** `config.py:36`. **Apply to:** all presence timings.

## No Analog Found

| File | Role | Reason |
|---|---|---|
| `backend/app/core/lifespan.py` sweep task | worker | lifespan is an empty `yield`; use the skill's "Lifespan and workers" guidance and RESEARCH.md Pattern 1 |

## Metadata

**Analog search scope:** `backend/app/**`, `backend/tests/test_realtime`, `frontend/src/{ws,state,chats,components}`, `docker-compose.yml`, `frontend/nginx.conf`
**Pattern extraction date:** 2026-11-28
