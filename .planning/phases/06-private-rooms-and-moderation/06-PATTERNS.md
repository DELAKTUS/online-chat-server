# Phase 6: Private Rooms and Moderation - Pattern Map

**Mapped:** 2026-11-28
**Files analyzed:** 38 (new and modified)
**Analogs found:** 34 / 38 (4 depend on Phase 5 or have no analog)

All paths are git-tracked source under `backend/` and `frontend/`. Line numbers are from the code as built through Phase 4.

## Verified facts about existing code

### 1. Join and leave write steps (research A1, A2, Open Question 3)

- `backend/app/services/room.py:70-107` `join_write_step(db, *, chat_id, user) -> tuple[Room, AfterCommit]` DOES lock the rooms row: line 73 `room_repository.get_for_update(db, chat_id=chat_id)` (`backend/app/repositories/room.py:26-33`, `.with_for_update(of=Room)`). A1 holds for join.
- The join write step ITSELF calls the policy: line 76 `refusal = await policy.join_refusal(db, room=room, user_id=user.id)`, then 403 at 77-78. There is no `policy.can_join`; the function is `policy.join_refusal` (`backend/app/policy.py:36-41`, returns `str | None`). It returns "This room can be joined only by invitation" for every private room (line 37-38) and "You are banned from this room" when a ban exists (39-40). Research A2 is WRONG: the write step is not separable. Accept cannot call `join_write_step` as is, since a private room always refuses. Phase 6 must split it: keep the lock, then ask the policy in the caller, then a shared `insert member + build after_commit` part. `join_room` (109-124) calls the step, commits once, catches `IntegrityError` on `pk_chat_members` into 409 "You are already a member of this room", then `run_after_commit`.
- `leave_room` (126-137) does NOT lock the room row. It reads `room_repository.get(db, chat_id)` (127), checks membership (130), `policy.can_leave` (133, `policy.py:48-49`, `room.owner_id != user_id`), `chat_member_repository.remove(db, id=(chat_id, user.id))` (135), commits, then `run_after_commit(lambda: hub.revoke_membership(user.id, chat_id))` (137). No ban row is written on leave. The ban and removal service must lock first (see Pattern 1 below) and leave should take `get_for_update` too (Open Question 3 resolved: Phase 6 adds it).
- `create_write_step` (22-53) inserts the owner `chat_members` row with role `admin` BEFORE the `rooms` row (lines 27-39), because the owner FK is not deferrable.
- After-commit work shape: `AfterCommit = Callable[[], Awaitable[None]]` (`backend/app/realtime/hub.py:19`), run by `run_after_commit(work)` (`hub.py:154-158`), which logs `"Post-commit step failed"` at warning and never raises.

### 2. Hub API (research A4, Pitfall 1)

`backend/app/realtime/hub.py`:
- `Hub.subscribe(connection, topic)` 54; `unsubscribe(connection, topic)` 62-66; `subscribe_user(user_id, topic)` 68-70; `unsubscribe_user(user_id, topic)` 72-74 (all synchronous). Both user variants iterate `self.topics.get(f"user:{user_id}", ())`, so they reach every live socket of the user.
- `publish(topic, event, *, exclude_user_id=None, droppable=False)` 83-96; `publish_union(topics, event)` 98-104.
- Lost-access path: `async def revoke_membership(self, user_id: int, chat_id: int) -> None` (141-148). Under `async with self.user_locks[user_id]` it publishes `MembershipRevoked(membership=MembershipRef(chat_id=chat_id))` to `user:{user_id}` and calls `unsubscribe_user`; after the lock it publishes `MemberLeft(member=MemberRef(chat_id, user_id))` to `chat:{chat_id}`. It has NO `cause` parameter (research A4 half-wrong: the function exists and is async, not synchronous). Phase 6 adds `cause` to this signature and to `MembershipRef`.
- Schemas: `backend/app/schemas/events.py:41-52` `MembershipRef(chat_id)`, `MembershipRevoked`; `ServerEvent` union at 82-93 (add `member.updated`, `room.updated`, `invitation.created`, `invitation.deleted` here); `MemberRef` 36-38; `MemberLeft` 45-47.
- WebSocket handshake (`backend/app/realtime/ws.py:46-55`): inside `async with hub.user_locks[connection.user_id]`, it calls `hub.register(connection)` (48), re-resolves the session, then `for chat_id in await policy.readable_chat_ids(...)`: `hub.subscribe(connection, f"chat:{chat_id}")` (53-54), all before `websocket.accept()` (55). `revoke_membership` takes the same per-user lock (hub.py:143), so a ban that commits after the handshake's membership read waits for the lock and then unsubscribes the new connection. The Pitfall 1 race is closed by `user_locks`; Phase 6 needs a test, not a handshake change. Subscription is by DB membership only; a banned user has no membership row, so `readable_chat_ids` (`policy.py:8-9`) excludes the chat.
- Typing/read paths guard on `f"chat:{id}" in connection.topics` (`ws.py:70,80`), so unsubscribing also silences them.

### 3. Rooms and chat_members migration, Alembic head (research A3, A14)

- Migration `backend/migrations/versions/0005_create_rooms.py:27-31`: `sa.ForeignKeyConstraint(["chat_id","owner_id"], ["chat_members.chat_id","chat_members.user_id"], name="fk_rooms_owner_member")`. Same in the model `backend/app/models/room.py:15-19`. NOT deferrable (no `deferrable=`/`initially=` anywhere: `grep deferr backend/` is empty). No `ondelete`, so default NO ACTION: deleting the owner's member row while the rooms row exists fails. Room delete must remove `rooms` before `chat_members`, or rely on `chats` CASCADE (see "Room delete" below).
- `chat_members.role`: `sa.String(8)` NOT NULL (`backend/migrations/versions/0004_create_chats.py:34`; model `backend/app/models/chat_member.py:27` `String(8)`). CHECK `ck_chat_members_role` = `role IN ('admin', 'member')` (0004:43; model 22). A14 confirmed: a `String(8)` `owner_role` column works.
- The PK is `pk_chat_members (chat_id, user_id)` (0004:42), so D-35's composite FK needs a new UNIQUE `(chat_id, user_id, role)` on `chat_members` first (research name `uq_chat_members_chat_user_role`), then a new FK `rooms(chat_id, owner_id, owner_role)` with `owner_role` pinned by `ck_rooms_owner_role_admin`, and the old `fk_rooms_owner_member` dropped by that name.
- Alembic head: `0006` (`backend/migrations/versions/0006_add_messages_reply_to_seq.py:6-7`, `revision = "0006"`, `down_revision = "0005"`). Files: 0001 to 0006 only. New migrations start at `0007` unless Phase 5 lands first; chain `down_revision` to the real head at execution time.
- Migration house style: one-line title docstring, `revision`/`down_revision`/`branch_labels`/`depends_on` header, explicit `downgrade` (0005:1-9, 60-65). `backend/tests/test_migrations.py:14-35` runs `command.upgrade(cfg,"head")`, `command.check(cfg)` and compares CHECK constraint names to the models, so every new model CHECK needs the same name in the migration.

### 4. room_bans (research A12-adjacent)

- Model `backend/app/models/room_ban.py:9-18`: PK `pk_room_bans (chat_id, user_id)`; `chat_id` FK `rooms.chat_id` ON DELETE CASCADE; `user_id` FK users CASCADE, indexed; `banned_by` nullable FK users ON DELETE SET NULL, indexed; `created_at` server default now. Imported by `backend/app/models/models.py:6`.
- Migration `0005_create_rooms.py:34-57` already creates it with `ix_room_bans_user_id` and `ix_room_bans_banned_by`. Phase 6 adds NO room_bans migration (CONTEXT D-14).
- Repository `backend/app/repositories/room_ban.py:9-22`: `RoomBanRepository(BaseRepository[RoomBan, BaseModel, BaseModel])` with only `banned_chat_ids(db, *, user_id, chat_ids) -> set[int]`. Phase 6 adds list-page (offset, `created_at` then `user_id`, joined to users for "banned by", K032) plus count, and uses inherited `create`/`remove`.
- Policy reads it only through `policy.banned_room_ids` (`policy.py:32-33`) and `policy.join_refusal` (36-41); the catalog reads it through `policy.banned_room_ids` in `services/room.py:149`.

### 5. Test fixtures and helpers

Backend, `backend/tests/conftest.py`:
- Autouse `fresh_hub` (50-63) clears the global `hub.topics/sessions/user_locks/closers/typing_relayed` and presence state after every test.
- `database_url` (66-69) and `db_engine` (72-78), session-scoped; `db` (81-107) is the savepoint session (`join_transaction_mode="create_savepoint"`) and monkeypatches `SessionLocal` in `auth_module` and `ws_module` to reuse it. Pitfall 11 applies: row-lock behaviour is hidden by the shared session; a lock-ordering test needs its own engine connections.
- Users: `user` (110-121, alice, password `correct-horse-battery`), `bob` (164-175). Clients: `client` (137-140), `signed_in_client` (154-161, alice logged in), `other_client` (143-151, a second alice session), `bob_client` (178-186).
- `add_message(chat_id, author_id, text)` (124-134).
- Sockets: `AsgiSocket` (189-218: `recv()` 2 s timeout, `send_text`, `disconnect`) and fixture `ws_connect(cookie, origin="http://test", host="test")` (221-233).
- No fixtures for rooms or members. Rooms are made inline: `make_room(client, name, visibility)` posting `/api/v1/rooms/` in `backend/tests/test_api/test_room_membership.py:12-15`; `open_socket(ws_connect, http)` (18-21; asserts the `websocket.accept` frame), `next_event(socket)` (24-25), `send(...)` (28-34). `backend/tests/test_policy.py:9-18` `make_chat(db, *member_ids)` and `:40` `make_room(db, owner_id, name, visibility)` build rooms through repositories. Wave 0 should lift `make_room`/`open_socket`/`next_event` into conftest or a `tests/helpers.py`, not re-copy them a third time (K010).
- Hub unit tests use a local `Hub()` (`backend/tests/test_realtime/test_hub.py:23-25`), `FakeSocket` (11-20), `connect(hub, user_id=..., session_id=...)` (28-35), `frames(connection)` (38-39), `settle(hub)` (42-43).
- Repository test example: `backend/tests/test_repositories/test_chat_member.py`.

Frontend:
- `frontend/src/test-utils.tsx` (29 lines): `jsonResponse(body, status)` 7-12, `renderAt(ui, path="/")` 14-24 (QueryClient with retry off, `MemoryRouter`; returns the client), `sentRequest(call)` 26-29 (`{url, method, body}` of the Nth `fetch` call). No `VirtuosoMockContext` helper exists.
- `frontend/src/test-setup.ts`: `FakeWebSocket` with `open()`, `receive(event)`, `drop(code)`, `instances`; stubs `fetch` with `vi.fn()` and `WebSocket`; `afterEach` cleanup and `fetch` reset.
- Virtuoso in tests: each test wraps the tree inline in `<VirtuosoMockContext.Provider value={{ viewportHeight: 600, itemHeight: 30 }}>` (`frontend/src/components/RightPanel.test.tsx:83,96`; `frontend/src/pages/ChatPage.test.tsx:95`). Rows are read with `screen.getByTestId("members-list").querySelectorAll("[data-index]")` (`RightPanel.test.tsx` `memberRows`). Research Wave 0 asked for a wrapper in test-utils; it does not exist yet, and a third copy would justify adding `renderWithVirtuoso` there.
- Navigation-state landing is tested with a tiny `Landing` component reading `useLocation().state.notice` (`RightPanel.test.tsx:70-73`).

### 6. Phase 3 delete, menu, right panel, routes, notice, event

- Delete policy: `backend/app/policy.py:26-29` `can_delete_message(db, *, user_id, chat_id, author_id) -> bool` returns `author_id == user_id and await can_post(...)`. It has no room or admin knowledge. The admin branch needs a membership role read (add a repository method that returns the viewer's role) and a `chats.kind == "room"` check (personal dialogs: Phase 7).
- Delete service: `backend/app/services/message.py:91-113` `delete_message(db, *, chat_id, seq, user)`: chat 404 (92-93), `can_read_chat` 403 (94-95), `get_for_update` message 404 (96-98), `author_id` read (99), `can_delete_message` 403 "You can delete only your own messages" (100-103), `message_repository.remove`, commit, publish `MessageDeleted(MessageRef(chat_id, seq, author_id))` (107-113). The admin branch changes only the policy and that 403 text. Route: `backend/app/api/v1/endpoints/messages.py:37-44` `DELETE /{chat_id}/messages/{seq}`, 204.
- Message actions menu: `frontend/src/components/MessageActionsMenu.tsx:6-62` takes `onReply`, optional `onEdit`, optional `onDelete`; renders items from `[["Reply",..],["Edit",..],["Delete",..]]` (38-57); an item shows only when its handler is set. Caller gating: `frontend/src/components/MessageRow.tsx:98-105` `onDelete={onDelete && confirmed.author_id === meId ? ... : undefined}`. The admin branch replaces `confirmed.author_id === meId` with "own message or viewer is room admin", so MessageRow/MessageList need an `isAdmin` prop from `ChatPage`. The confirmation is `frontend/src/pages/ChatPage.tsx:202-214` `<ConfirmDialog title="Delete message?" action="Delete" .../>`; D-13 title "Delete bob's message?" for others' messages needs the author name there (`displayName` helper exists at MessageRow.tsx top).
- Right panel: `frontend/src/components/RightPanel.tsx:68-138`. Sections: Room info (96-106), Admins `ul aria-label="Admins"` (107-116), Members Virtuoso `data-testid="members-list"` (117-128), then the leave block (129-135: owner sees "You own this room and cannot leave it."). `[Invite user]` and `[Manage room]` go after the Room info section or before the leave block, inside `room && me`. Member data: `useQuery(["members", chatId])` (71-82), `staleTime: Infinity`, GET `/api/v1/chats/{chat_id}/members`. `Member.role` is `owner|admin|member` so the viewer's role comes from `members.data.find(m => m.user_id === me.id)`. "Public room"/"Private room" text at line 100.
- `/private-rooms` placeholder: `frontend/src/App.tsx:48-53` (`PlaceholderPage text="Private rooms are listed in the sidebar under ROOMS."`); the top-menu link is `frontend/src/components/AppLayout.tsx:54` `<Link to="/private-rooms">Private Rooms</Link>`. The count "Private Rooms (1)" edits that one element.
- Lost-access landing: the redirect is `frontend/src/pages/ChatPage.tsx:157-166` (`<Navigate to="/public-rooms" replace state={{ notice: revokedNotice ?? "You no longer have access to this room" }} />`), where `revokedNotice = useChatStore(state => state.revoked[chatId])` (46). The notice renders at `frontend/src/pages/PublicRoomsPage.tsx:11,55` (`useLocation().state.notice`, `<p role="status">{notice}</p>`). The notice text is set in the event handler `frontend/src/ws/events.ts:56-67`, which hardcodes `` `You left #${name}` `` (61) via `useChatStore.getState().setRevoked(chatId, ...)` (`frontend/src/state/chatStore.ts:17-18,39-40`). D-29 replaces line 61 with a per-`cause` text map. `RightPanel.tsx:40` (the leave mutation) navigates with its own `You left #${name}`.
- `membership.revoked` schema: backend `events.py:41-52`; client `frontend/src/api/schema.d.ts:652` (generated by `npm run gen:api`; regenerate, do not hand-edit); handler `events.ts:56-67` (drops chat-list entry, removes `messagesKey(chatId)` and `["members", chatId]` queries).
- Member events on the client: `member.joined` `events.ts:39-50`, `member.left` 51-55 (these patch `["members", chat_id]`); add `member.updated` (replace the row by `user_id`) and `room.updated` (patch `["chat-list"]` room object) beside them.

### Divergences from the research (A1-A14)

| Research | Real code |
|----------|-----------|
| A1 join and leave share a room lock | join locks (`room.py:73`); leave does not |
| A2 join write step separable from `can_join` | not separable; `join_refusal` is called inside the step (`room.py:76`); the policy function is `join_refusal`, not `can_join` |
| A3 FK name and deferrability readable | `fk_rooms_owner_member`, not deferrable |
| A4 sync unsubscribe plus cause-taking lost-access function | unsubscribe is sync; `revoke_membership` is async and takes no cause |
| A14 role is varchar/text | `String(8)`, CHECK `ck_chat_members_role` |
| "Phase 2 unbuilt", "File Exists?" column | `tests/test_api/test_rooms.py`, `test_room_membership.py`, `test_realtime/`, `test_services/` and `test_repositories/test_chat_member.py` exist; `test_policy.py` exists (114 lines); no `tests/test_repositories/test_room.py` |
| Repositories `room_ban.py`, `room.py` are Phase 2 files to extend | confirmed; `UserRepository` has only `get_by_email` (`repositories/user.py:13-14`) |

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|-------------------|------|-----------|----------------|-------|
| `backend/migrations/versions/0007_create_room_invitations.py` (new) | migration | CRUD | `0005_create_rooms.py` | exact |
| `backend/migrations/versions/0008_owner_admin_role.py` (new) | migration | transform | `0006_add_messages_reply_to_seq.py` | role-match |
| `backend/app/models/room_invitation.py` (new) | model | CRUD | `models/room_ban.py` | exact |
| `backend/app/models/models.py` (mod) | config | - | itself | exact |
| `backend/app/models/room.py` / `chat_member.py` (mod, D-35) | model | CRUD | itself (`room.py:15-19`) | exact |
| `backend/app/repositories/room_invitation.py` (new) | repository | CRUD | `repositories/room_ban.py` | exact |
| `backend/app/repositories/room_ban.py` (mod) | repository | CRUD | `repositories/chat_member.py:79-94` (join to users) | role-match |
| `backend/app/repositories/chat_member.py` (mod: role of viewer, remove by key, update role) | repository | CRUD | itself | exact |
| `backend/app/repositories/chat.py` (mod: Core delete of room children) | repository | CRUD | `repositories/chat_member.py:53-68` (Core `update`) | partial |
| `backend/app/repositories/room.py` (mod) | repository | CRUD | itself (`get_for_update`) | exact |
| `backend/app/repositories/user.py` (mod: `get_by_username`) | repository | CRUD | `get_by_email` (13-14) | exact |
| `backend/app/schemas/room_ban.py`, `room_invitation.py` (new) | schema | request-response | `schemas/room.py`, `schemas/member.py` | exact |
| `backend/app/schemas/room.py` (mod: `RoomUpdate`, role body) | schema | request-response | `RoomCreate` (16-42) | exact |
| `backend/app/schemas/events.py` (mod) | schema | event-driven | itself (31-52, 82-93) | exact |
| `backend/app/policy.py` (mod) | policy | request-response | itself (36-49) | exact |
| `backend/app/realtime/hub.py` (mod: cause) | hub | pub-sub | `revoke_membership` (141-148) | exact |
| `backend/app/services/room_moderation.py` (new) | service | CRUD + event-driven | `services/room.py:126-137` and `70-124` | exact |
| `backend/app/services/room_invitation.py` (new) | service | CRUD + event-driven | `services/room.py` join pair | exact |
| `backend/app/services/room.py` (mod: settings, delete step, lock in leave, join split) | service | CRUD | itself | exact |
| `backend/app/services/message.py` (mod: admin branch) | service | CRUD | itself (91-113) | exact |
| `backend/app/api/v1/endpoints/rooms.py` (mod) | route | request-response | itself (24-56) | exact |
| `backend/app/api/v1/endpoints/invitations.py` (new) | route | request-response | `endpoints/rooms.py` | exact |
| `backend/app/api/v1/api.py` (mod) | config | - | itself (7-12) | exact |
| `backend/tests/...` (policy, services, api, repositories, hub, migration) | test | - | see Test patterns | exact |
| `frontend/src/rooms/ManageRoomDialog.tsx` (new) + tab bodies | component | request-response | `components/CreateRoomDialog.tsx` + `RightPanel.tsx` | role-match |
| `frontend/src/rooms/InviteForm.tsx` (new) | component | request-response | `CreateRoomDialog.tsx` form | role-match |
| `frontend/src/pages/PrivateRoomsPage.tsx` (new) | component | CRUD + event-driven | `pages/PublicRoomsPage.tsx` | exact |
| `frontend/src/components/RightPanel.tsx` (mod) | component | request-response | itself | exact |
| `frontend/src/components/AppLayout.tsx` (mod: count) | component | - | itself (54) | exact |
| `frontend/src/components/MessageActionsMenu.tsx`, `MessageRow.tsx`, `pages/ChatPage.tsx` (mod) | component | request-response | themselves | exact |
| `frontend/src/ws/events.ts` (mod) | hook/dispatcher | event-driven | itself (39-67) | exact |
| `frontend/src/App.tsx` (mod) | route | - | itself (48-53) | exact |
| `frontend/src/test-utils.tsx` (mod) | test util | - | itself | exact |
| `frontend/src/**/*.test.tsx` (new) | test | - | `RightPanel.test.tsx`, `PublicRoomsPage.test.tsx` | exact |
| Room delete blob unlink and attachment cascade (mod) | service | file-I/O | none yet (Phase 5, `05-CONTEXT.md` D-25) | none |
| Download route lost-access check | route | file-I/O | none yet (Phase 5, `05-CONTEXT.md` D-25, D-26) | none |
| MUC outcast / destroy hooks | service | event-driven | none yet (Phase 9, `09-CONTEXT.md` D-23, D-27) | none |
| Real-lock concurrency test (two connections) | test | - | none (conftest has only the savepoint session) | none |

## Pattern Assignments

### Backend

#### `backend/app/services/room_moderation.py` (service, CRUD + event-driven)

**Analog:** `backend/app/services/room.py` (leave `126-137`, join `70-124`).

Imports to copy (`room.py:1-19`): `from fastapi import HTTPException`, `from sqlalchemy.exc import IntegrityError`, `from app import policy`, `from app.realtime.hub import AfterCommit, hub, run_after_commit`, repositories as `xxx_repository` singletons, schemas aliased `as RoomSchema`.

Write-step plus after-commit shape (`room.py:70-107`, trimmed):
```python
room = await room_repository.get_for_update(db, chat_id=chat_id)
if room is None:
    raise HTTPException(status_code=404, detail="Room not found")
refusal = await policy.join_refusal(db, room=room, user_id=user.id)
if refusal:
    raise HTTPException(status_code=403, detail=refusal)
...
async def after_commit() -> None:
    hub.subscribe_user(member.user_id, topic)
    hub.publish(topic, MemberJoined(member=member))
return room, after_commit
```
Ban/remove: lock the room via `get_for_update` FIRST (Pattern 1), call the policy matrix, `chat_member_repository.remove(db, id=(chat_id, target_id))` and `room_ban_repository.create(db, obj_in={...})` in one transaction, `await db.commit()`, then `await run_after_commit(lambda: hub.revoke_membership(target_id, chat_id, cause))` exactly as `leave_room` does (`room.py:135-137`). Refusals are `HTTPException(403|404|409, detail=<D-03 text>)` raised in the service after policy (rule file Errors). Unban: `remove` of the ban row, commit once, no hub call (D-16).

Constraint-name mapping for races (copy from `room.py:59-66, 113-122`, also `services/auth.py:76-81`):
```python
except IntegrityError as exc:
    await db.rollback()
    if isinstance(exc.orig, psycopg.Error) and exc.orig.diag.constraint_name == "pk_room_bans":
        raise HTTPException(status_code=409, detail=...) from exc
    raise
```

#### `backend/app/services/room_invitation.py` (service, CRUD + event-driven)

**Analog:** `services/room.py` join pair (70-124). Invite: resolve username through `user_repository.get_by_username`; 409 on `IntegrityError` for `pk_room_invitations`. Accept: lock room, ask policy (member, ban, private), then the join insert and invitation delete in the same transaction, commit, `run_after_commit(after_commit)` where `after_commit` is the join's (`room.py:96-105`: `hub.subscribe_user`, `MemberJoined`, presence) plus `InvitationDeleted` to `user:{id}`. This needs the join insert extracted from `join_write_step` so both callers share it (K010).

#### `backend/app/services/room.py` (settings, delete step, lock in leave)

**Analog:** itself. Settings update: copy `create_room`'s `except IntegrityError` mapping on `uq_rooms_name` to 409 "This room name is taken" (`room.py:59-66`). `RoomUpdate` copies the validators of `RoomCreate` (`schemas/room.py:21-42`). Room delete: a no-commit step returning an `AfterCommit` (same signature shape as `create_write_step`), then the route commits once and calls `run_after_commit`. Delete order matters: `rooms` references `chat_members` via `fk_rooms_owner_member` (NO ACTION), and `rooms.chat_id` cascades from `chats`. Delete the `chats` row (CASCADE reaches rooms, chat_members, messages, room_bans) or delete `rooms` first; collect member ids and invitee ids BEFORE deleting (K023: one statement, one snapshot; `RETURNING` for the invitees).

#### `backend/app/policy.py` (moderation matrix, settings, delete, invite, admin delete)

**Analog:** itself. Style: module-level async functions with keyword-only args after `db`, reading through repositories only (`policy.py:1-49`); refusal-text functions return `str | None` (`join_refusal`, 36-41), boolean checks return `bool` (`can_leave`, 48-49). Follow `join_refusal` for the matrix (return the D-03 text or None) and `can_delete_message` for the admin branch. Import repositories at module top (K012).

#### `backend/app/realtime/hub.py` (cause on revoke)

**Analog:** `revoke_membership` (141-148). Add `cause: MembershipCause` and pass it into `MembershipRef(chat_id=..., cause=...)`. Callers to update: `services/room.py:137` (leave passes `left`). Grep before the edit: `rg "revoke_membership|MembershipRef" backend`.

#### `backend/app/schemas/events.py`

**Analog:** itself. New events follow `MemberJoined` (31-33): `class X(BaseModel): type: Literal["x.y"] = "x.y"; <key>: <Model>`. Add each to the `ServerEvent` union (82-93). `MemberRole` is in `schemas/member.py:7-10`. `Room` schema is `schemas/room.py:45-52`. Wire enums are `StrEnum` here (`RoomVisibility`, `MemberRole`), so new `cause` and role-change enums use `StrEnum` too (rule file says `str, Enum`; the codebase uses `StrEnum`; follow the codebase).

#### `backend/app/api/v1/endpoints/rooms.py` and `invitations.py`

**Analog:** `rooms.py:15-56`. Pattern:
```python
@router.post("/{chat_id}/leave", status_code=204, response_model=None)
async def leave_room(chat_id: RowId, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    await room_service.leave_room(db, chat_id=chat_id, user=user)
```
`RowId` and `current_user` from `app.api.dependencies:11,30`. Paginated list copies `rooms.py:42-56` (skip/limit/`PaginatedResponse`). Register a new router in `api/v1/api.py` with `include_router(invitations.router, prefix="/invitations", tags=["invitations"])` (line 11 style). Endpoint modules stay route-thin.

#### Username lookup (`repositories/user.py`, new schema field)

**Analog:** `UserRepository.get_by_email` (`repositories/user.py:13-14`): `return await db.scalar(select(User).where(User.email == email))`. `get_by_username` the same on `User.username`. Validate the lookup field with `USERNAME_PATTERN` (`schemas/user.py:27`, `re.compile(r"[a-z0-9._-]{3,32}")`) and the lowercasing in `UserCreate._validate_username` (`schemas/user.py:60-70`). Do NOT reuse `UserCreate`'s validator for lookups: it also rejects `RESERVED_USERNAMES` (`schemas/user.py:10`), and a real user named like a reserved name must still be invitable (research Pitfall 5).

#### `backend/app/models/room_invitation.py`, `repositories/room_invitation.py`

**Analog:** `models/room_ban.py:9-18` (composite PK named `pk_...`, FKs with `ondelete`, `index=True` on each FK, `created_at` `server_default=func.now()`) and `repositories/room_ban.py:9-22` (`BaseRepository[Model, BaseModel, BaseModel]`, singleton at module end, keyword-only args). `inviter_id` NOT NULL with CASCADE; `invitee_id` CASCADE (CONTEXT Phase 8 D-05/D-06). Register in `models/models.py`. Mirror in the migration like `0005:34-57`.

#### Migrations

**Analog:** `0005_create_rooms.py` (create table plus explicit indexes plus downgrade) for invitations; `0006` (`op.create_check_constraint`, `op.drop_constraint(..., type_="check")`) for the owner-role change. Write the D-35 FK change by hand (drop `fk_rooms_owner_member`, add the unique, add the column with backfill, add the FK), and keep `Room.__table_args__` in sync so `command.check` passes.

#### Backend tests

**Analogs:** policy `backend/tests/test_policy.py` (`make_chat`, `make_room`, plain `async def test_...(db, user, ...)`); API `backend/tests/test_api/test_room_membership.py` (full HTTP flow with sockets: `open_socket`, `next_event`, assert event `type`); hub `backend/tests/test_realtime/test_hub.py` (`Hub()`, `connect`, `frames`); migration `backend/tests/test_migrations.py` runs automatically on any new migration; repository `backend/tests/test_repositories/test_chat_member.py`; service `backend/tests/test_services/test_chat.py`. Tests mirror `app/` (rule file Tests).

### Frontend

#### `frontend/src/pages/PrivateRoomsPage.tsx`

**Analog:** `frontend/src/pages/PublicRoomsPage.tsx`. Copy: imports (1-5), `useQuery`/`useMutation` with `client.GET`/`client.POST` and `if (error) throw error` (22-48), `errorMessage` for row-level errors (64, 88-90), the `<main className="mx-auto mt-8 max-w-3xl p-4">` + `<h1>` shell (53-54), `<li className="border-b border-gray-200 py-2">` rows (68), invalidation `queryClient.invalidateQueries({ queryKey: ["chat-list"] })` plus `navigate(`/chats/${chatId}`)` after a join (44-47). Invitations are unpaged (research Open Question 2).

#### `frontend/src/rooms/ManageRoomDialog.tsx` and tab bodies

**Analogs:** `frontend/src/components/CreateRoomDialog.tsx` (Radix `Dialog` structure: `Dialog.Root open onOpenChange` resetting the mutation, `Dialog.Portal`, `Overlay className="fixed inset-0 bg-black/30"`, `Content aria-describedby={undefined} className="fixed top-1/4 left-1/2 w-96 -translate-x-1/2 border border-line bg-white p-4"`, `Dialog.Title`, `<form onSubmit>`, `FIELD` class constant, mutation `onSuccess` patching `["chat-list"]` with `setQueryData`); `RightPanel.tsx:15-20, 84-92` (sort and presence statuses via `usePresenceStore`, `STATUS_RANK`) and 117-128 (`Virtuoso` with `computeItemKey` and `itemContent`) for the virtualised Members table. Use Radix `Tabs` from `radix-ui` (same barrel import as `import { Dialog } from "radix-ui"`). Members table reads `["members", chatId]` (no new endpoint, D-11).

#### Confirmations (ban, remove, delete room, admin message delete)

**Analog:** `frontend/src/components/ConfirmDialog.tsx:4-51` and its use in `RightPanel.tsx:44-65` (`LeaveRoom`): own `open` state, `onOpenChange` resets the mutation, `title`, `action`, `pending`, `error={mutation.isError ? errorMessage(mutation.error) : null}`, optional `trigger`. ConfirmDialog has no description line, so the extra D-14 line ("bob cannot rejoin until unbanned.") and D-34 line need a small `description?: string` prop (one call-site family, add the prop rather than a second dialog component). Cancel first focus: Radix `AlertDialog.Cancel` receives focus by default in AlertDialog.

#### `frontend/src/ws/events.ts` (new events, cause text)

**Analog:** itself. New `case` blocks follow `member.joined` (39-50) and `member.left` (51-55): `queryClient.setQueryData<Member[]>(["members", id], (old) => old && ...)`. The per-cause text replaces `events.ts:61`. Add a `["invitations"]` cache patch for `invitation.created` / `invitation.deleted` in the same dispatcher. Types come from `components["schemas"]` (`events.ts:8-10`); run `npm run gen:api`.

#### Right panel, menu, top menu, routes

**Analogs:** themselves (see fact 6). `RightPanel.tsx` gains buttons beside `LeaveRoom` using the `className="mt-2 rounded-sm border border-accent px-3 py-1 text-accent"` button style (57-62). `AppLayout.tsx:54` swaps the static link for one that reads the invitations cache count. `App.tsx:48-53` swaps `PlaceholderPage` for `PrivateRoomsPage`.

#### Frontend tests

**Analogs:** `frontend/src/components/RightPanel.test.tsx` (mockApi + `renderAt` + `VirtuosoMockContext` + `Landing`), `frontend/src/pages/PublicRoomsPage.test.tsx` (notice, join refusal, `Load more`), `frontend/src/components/AppLayout.test.tsx` (top-menu), `frontend/src/ws/events.test.ts` (dispatcher cases), `frontend/src/components/CreateRoomDialog.test.tsx` (dialog form).

## Shared Patterns

### One transaction, commit once, then hub work
**Source:** `backend/app/services/room.py:126-137` and `backend/app/realtime/hub.py:154-158`
**Apply to:** every Phase 6 service function that writes
```python
await chat_member_repository.remove(db, id=(chat_id, user.id))
await db.commit()
await run_after_commit(lambda: hub.revoke_membership(user.id, chat_id))
```
Repository methods flush and never commit (`backend/app/repositories/base.py`).

### Lock the room row first, then ask policy
**Source:** `backend/app/services/room.py:73-78` (`get_for_update` then policy refusal then 403/404)
**Apply to:** ban, remove, role change, accept, leave, settings, delete

### Errors
**Source:** `room.py:59-66`; rule file Errors table
**Apply to:** all new routes: 403 policy, 404 missing, 409 from a caught unique constraint (`psycopg` `diag.constraint_name`), 422 validation; never 401 for refusals.

### Auth dependency
**Source:** `backend/app/api/dependencies.py:30-31` `current_user`, `RowId` at 11
**Apply to:** every new route.

### Frontend mutation plus error display
**Source:** `frontend/src/components/RightPanel.tsx:27-42, 44-65`; `frontend/src/api/errors.ts:1-8` `errorMessage()`
**Apply to:** every dialog and row action; D-03 and D-23 texts surface through `detail` strings unchanged.

### Typed API client
**Source:** `client.GET`/`client.POST` with `params: { path: { chat_id } }` (`RightPanel.tsx:29-31, 76-78`); regenerate `frontend/src/api/schema.d.ts` with `npm run gen:api` after backend schema changes.

## No Analog Found

| File / concern | Role | Data Flow | Reason |
|----------------|------|-----------|--------|
| Room delete: attachment rows cascade, blob unlink after commit, orphan reconcile | service | file-I/O | analog: none yet (Phase 5), see `.planning/phases/05-attachments/05-CONTEXT.md` D-25, D-26, D-27 |
| Download route re-check after ban/removal/room delete (Pitfall 8, A9 cache header) | route | file-I/O | analog: none yet (Phase 5), same decision ids |
| `Cache-Control: private, no-cache` verification | test | request-response | analog: none yet (Phase 5) |
| MUC outcast on ban, clear on unban, destroy on delete, title sync on settings | service | event-driven | analog: none yet (Phase 9), `09-CONTEXT.md` D-23, D-27; leave the after-commit slot only |
| Two-connection lock-order/deadlock test (Pitfall 6, 11) | test | - | `conftest.py` has only the savepoint session; needs its own engine connections |
| Right-panel member menu | component | - | not built in this phase (D-07); Phase 7 |

## Metadata

**Analog search scope:** `backend/app/**`, `backend/migrations/versions/`, `backend/tests/**`, `frontend/src/**`
**Files read:** about 45 (full reads of all analogs named above)
**Pattern extraction date:** 2026-11-28
**Known gaps:** `schema.d.ts` was not read in full (only the `membership.revoked` line located); Phase 7 and Phase 8 files do not exist.
