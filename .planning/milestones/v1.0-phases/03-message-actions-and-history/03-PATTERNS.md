# Phase 3: Message Actions and History - Pattern Map

**Mapped:** 2026-11-28
**Files analyzed:** 24 (modified unless marked NEW)
**Analogs found:** 23 / 24
All analog paths verified in tracked source (`git ls-files`). Phase 2 code exists; line numbers are from the current tree.

## File Classification

| File | Role | Data Flow | Closest Analog | Match |
|------|------|-----------|----------------|-------|
| backend/migrations/versions/0006_add_messages_reply_to_seq.py (NEW) | migration | batch | 0005_create_rooms.py (CheckConstraint style), 0004 (messages DDL) | role-match |
| backend/app/models/message.py | model | CRUD | itself (+ viewonly self-relationship, RESEARCH Pattern 1) | exact |
| backend/app/schemas/message.py | schema | transform | itself (MessageCreate validator, Message read) | exact |
| backend/app/schemas/events.py | schema | pub-sub | itself (MessageCreated, MemberLeft, MemberRef, ServerEvent union) | exact |
| backend/app/repositories/message.py | repository | CRUD | itself (get_page joinedload) | exact |
| backend/app/services/message.py | service | CRUD + pub-sub | itself (send: policy, tx, run_after_commit publish) | exact |
| backend/app/policy.py | policy | request-response | itself (can_post / can_read_chat) | exact |
| backend/app/api/v1/endpoints/messages.py | endpoint | request-response | itself (send_message / list_messages) | exact |
| backend/app/realtime/ws.py | realtime | event-driven | itself (receive loop, line 45-46) | role-match |
| backend/app/realtime/hub.py | realtime | pub-sub | itself (publish, revoke_membership) | role-match |
| backend/tests/test_services/test_message.py | test | CRUD | itself (committed_chat fixture) | exact |
| backend/tests/test_realtime/test_ws.py, test_hub.py | test | event-driven | itself | exact |
| backend/tests/test_api/test_messages.py, test_policy.py, test_migrations.py | test | request-response | themselves | exact |
| frontend/src/api/schema.d.ts | generated | transform | regen via npm run gen:api | exact |
| frontend/src/chats/messages.ts | utility | CRUD cache | itself (mergeIntoCache, resyncMessages, fetchMessagePage) | exact |
| frontend/src/ws/events.ts | utility | event-driven | itself (handleServerEvent switch) | exact |
| frontend/src/ws/socket.ts | utility | event-driven | itself (resyncOpenChats, ws.onopen) | exact |
| frontend/src/state/chatStore.ts | store | event-driven | itself (pending map per chat) | exact |
| frontend/src/components/MessageList.tsx | component | streaming | itself (Virtuoso, firstItemIndex anchor, Header) | exact |
| frontend/src/components/MessageRow.tsx | component | request-response | itself | exact |
| frontend/src/components/Composer.tsx | component | request-response | itself | exact |
| frontend/src/components/MessageActionsMenu.tsx, DeleteMessageDialog.tsx, TypingLine.tsx, NewMessagesPill.tsx, ReplyChip (NEW) | component | request-response | Radix: CreateRoomDialog.tsx | role-match |
| frontend/src/pages/ChatPage.tsx | component | request-response | itself (wires Composer/MessageList) | exact |
| frontend/src/**/*.test.tsx (new tests) | test | - | Composer.test.tsx, ws/events.test.ts, ws/socket.test.ts | exact |

## Pattern Assignments

### backend/migrations/versions/0006_add_messages_reply_to_seq.py (migration)
**Analog:** 0005_create_rooms.py. Header: one-line docstring, `revision = "0006"`, `down_revision = "0005"`, `branch_labels = None`, `depends_on = None` (0005 lines 1-9).
Constraint style (0005 lines 24-27) -> use `op.add_column("messages", sa.Column("reply_to_seq", sa.BigInteger(), nullable=True))` and `op.create_check_constraint("ck_messages_reply_to_seq", "messages", "reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq)")`; downgrade drops both. No FK (D-02). Existing messages table: 0004 lines 47-69 (`ck_messages_text_size`, `uq_messages_chat_seq`).

### backend/app/models/message.py
**Analog:** itself, lines 21-40. Add to `__table_args__` (line 23-27) next to `ck_messages_text_size`:
```python
CheckConstraint("reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq)", name="ck_messages_reply_to_seq"),
```
Column like line 31 (`seq`): `reply_to_seq: Mapped[int | None] = mapped_column(BigInteger)`. Relationship beside `author` (line 40): RESEARCH Pattern 1 viewonly `reply_to` with `lazy="raise"`, primaryjoin on (chat_id, reply_to_seq) -> (chat_id, seq). Add `and_, foreign, remote` imports at top (K012).

### backend/app/schemas/message.py
**Analog:** itself. `MessageCreate` (lines 12-25) gains `reply_to_seq: int | None = Field(None, ge=1)`; reuse the validator body (lines 16-25) for an edit schema `MessageUpdate` (K010: share one text validator, do not copy it). `Message` read schema (lines 28-36) gains `reply_to_seq`, `reply_to: MessageQuote | None`, `edited_at`, `snippet`; keep `ConfigDict(from_attributes=True)`. Author field type reuse: `UserRef` (line 7). `quote_snippet` from RESEARCH Pattern 2. Rule file: Update schema fields optional, null rejected on non-nullable column.

### backend/app/schemas/events.py
**Analog:** itself. Removal event shape = `MemberLeft` (lines 19-30):
```python
class MemberRef(BaseModel):
    chat_id: int
    user_id: int
class MemberLeft(BaseModel):
    type: Literal["member.left"] = "member.left"
    member: MemberRef
```
Add `MessageUpdated(message: Message)` like `MessageCreated` (lines 9-11), `MessageRef(chat_id, seq, author_id: int | None)` + `MessageDeleted`, typing event; extend the union at lines 38-40 (`ServerEvent = Annotated[... | ..., Field(discriminator="type")]`). A second client-message union with bare names (`typing`) goes in the same module, built with `TypeAdapter` like line 41.

### backend/app/repositories/message.py
**Analog:** itself, `get_page` lines 14-30:
```python
stmt = select(Message).where(Message.chat_id == chat_id).options(joinedload(Message.author))
```
Change to one shared option set (author + `joinedload(Message.reply_to).joinedload(Message.author)`), reused by the new `get(chat_id, seq)` loader and `get_for_update(db, *, chat_id, seq)` (`select(Message).where(chat_id, seq).with_for_update()`). Keyword-only args after `db`. No commit in repository. Delete via inherited `remove` (base.py lines 58-63); update via `update` (base.py 42-56; `func.now()` as value works).

### backend/app/services/message.py
**Analog:** `send` lines 18-47 and `history` 49-71.
Policy-then-404 order and error texts (lines 21-24):
```python
if await chat_repository.get(db, chat_id) is None:
    raise HTTPException(status_code=404, detail="Chat not found")
if not await policy.can_post(db, user_id=user.id, chat_id=chat_id):
    raise HTTPException(status_code=403, detail="You are not a member of this chat")
```
Publish after commit (lines 41-46):
```python
async def publish() -> None:
    hub.publish(f"chat:{chat_id}", MessageCreated(message=MessageSchema.model_validate(message)))
await run_after_commit(publish)
```
Copy for `edit_message` (`MessageUpdated`) and `delete_message` (`MessageDeleted`; read `author_id` before delete). `send` must validate `reply_to_seq <= chat.last_seq` (422/409 per rule table) and reload the created row with the reply loader before publish so the event carries the quote (current code publishes the refreshed row, which would have `reply_to` unloaded and, with `lazy="raise"`, error). Full edit/delete bodies: RESEARCH Pattern 3. Rollback/IntegrityError handling pattern lines 32-39.

### backend/app/policy.py
**Analog:** `can_post` lines 16-17. Add `can_edit_message` / `can_delete_message` taking primitives (`user_id, chat_id, author_id`), `author_id == user_id and await can_post(...)`.

### backend/app/api/v1/endpoints/messages.py
**Analog:** lines 14-21 (route, `response_model`, `Depends(get_db)`, `Depends(current_user)`, thin service call). Add `PATCH "/{chat_id}/messages/{seq}"` (response_model MessageSchema) and `DELETE` (`status_code=204`). Path ints with `Path(ge=1)`. Prefix is set in api/v1/api.py; do not repeat.

### backend/app/realtime/ws.py and hub.py (typing)
**Analog:** ws.py lines 45-46:
```python
while (await websocket.receive())["type"] != "websocket.disconnect":
    logger.debug("Ignored client frame")
```
Replace with parse via client-message adapter, ignore on validation failure (Phase 2 D-04), throttle per (user, chat) 2 s, `async with SessionLocal() as db:` for `policy.can_post` (ws.py line 26 and 37 show the one-unit-of-work pattern; policy call line 41). Hub: `publish` (hub.py 82-88) needs an `exclude: Connection`/user-id param so the sender's own tabs get no echo; keep the QueueFull -> `self.close(connection, 1013)` behaviour. Throttle timeout is a Settings field (rule file: no literals). Business rules (can_post) stay out of hub.

### Backend tests
**Analog:** tests/test_services/test_message.py lines 1-60 (`committed_chat` fixture with real committed rows for races; use for delete-vs-edit `FOR UPDATE` test). tests/test_realtime/test_ws.py lines 1-30 (`ws_connect`, `hub.topics`, `connection.queue`). Add D-02 CHECK test via migration test file (test_migrations.py), EXPLAIN check per K029 on 10,000 seeded messages.

### frontend/src/chats/messages.ts
**Analog:** itself. `mergeIntoCache` (28-42) / `mergeMessages` (22-26) are the only cache writers: add `patchMessage` and `removeMessage(queryClient, chatId, seq)` beside them, same `setQueryData<MessagesCache>(messagesKey(chatId), (old) => old && {...})` shape; edit must also patch loaded replies whose `reply_to_seq` matches (use `snippet`). `resyncMessages` (55-67) is the loop template for the D-08 `before_seq` re-read: `fetchMessagePage(chatId, { before_seq, limit })` (44-53) with a per-chat deleted-seq set so late pages never resurrect a delete (D-09). Do not use `mergeMessages` blindly in re-read: it re-inserts by seq.

### frontend/src/ws/events.ts
**Analog:** itself, switch lines 11-42; add cases `message.updated`, `message.deleted`, typing event:
```ts
case "message.created":
  mergeIntoCache(queryClient, event.message.chat_id, [event.message]);
  break;
```
Test analog: ws/events.test.ts.

### frontend/src/ws/socket.ts
**Analog:** `resyncOpenChats` lines 32-45: active chats call `resyncMessages(...).catch(() => queryClient.resetQueries(...))`; inactive are `removeQueries` (D-10 already satisfied). Chain the D-08 re-read after the resync promise; capture the held range before it. Test analog: socket.test.ts. Typing send: `ws.send(JSON.stringify({type:"typing", typing:{chat_id}}))` on the module-level `socket` (line 8). Note `main.tsx` builds `new QueryClient()` with defaults; set history query `staleTime: Infinity`/`refetchOnWindowFocus: false` or loaded pages are discarded.

### frontend/src/state/chatStore.ts
**Analog:** `pending` map (lines 14-18, 26-48): per-chat record + immutable `set((state) => ({ x: { ...state.x, [chatId]: ... } }))`. Use the same shape for typing names per chat, reply/edit target, set-aside draft, new-message count. Stable empty array constant (`NO_PENDING` in MessageList line 16) to avoid selector re-render.

### frontend/src/components/MessageList.tsx
**Analog:** itself. Replace the `LoadOlder` Header (lines 21-32, button-based) with a fixed-height row with loading / error+Retry / beginning states (D-28), driven by `startReached` and the existing `loadOlder` mutation (58-63). Existing `firstItemIndex` anchor logic (50-56) already handles prepend; keep it. `followOutput="auto"` (92) becomes a callback (follow only at bottom, force on own send); add `atBottomStateChange`. Add anchor-restore around row removal while scrolled up (RESEARCH: removal above viewport shifts view). `computeItemKey` (94-96) stays seq-keyed so deleted rows do not remount neighbours.

### frontend/src/components/MessageRow.tsx
**Analog:** itself. Name rule lines 26-32 (`You` / `deleted user` / username) is the one name function; reuse it for quote ("replied to Bob") and chip. Render quote line, "(edited)" gray span when `edited_at`, action menu button. Plain text only, `whitespace-pre-wrap` (line 35), no `dangerouslySetInnerHTML`. Failed/sending branch lines 44-54 stays.

### frontend/src/components/Composer.tsx
**Analog:** itself. `onKeyDown` Enter/IME guard (18-28), byte counter (3-10, 45-50). Extend: edit mode (Save button, Esc cancel, draft set-aside), reply chip slot above the textarea row, throttled typing send (3 s) on change, disabled while editing for typing. Current prop is `onSend(text)`; extend rather than fork.

### New components (Menu, Delete dialog, chip, typing line, pill)
**Analog:** components/CreateRoomDialog.tsx lines 1-45: `import { Dialog } from "radix-ui"`, `useMutation` + `client.POST`, `if (error) throw error`, `errorMessage` from api/errors, shared class const `FIELD`. No DropdownMenu or AlertDialog exists yet in the repo: take them from the same `radix-ui` barrel import (`DropdownMenu`, `AlertDialog`). Use `client.PATCH/DELETE("/api/v1/chats/{chat_id}/messages/{seq}")` from api/client.ts.

## Shared Patterns
- **Commit then publish, failure never fails request:** services/message.py lines 41-46 + hub.py `run_after_commit` (121-125). Apply to edit, delete.
- **Policy in app/policy.py only:** all authorization (edit, delete, typing relay) asks policy; endpoint code has none.
- **Eager loading:** one joinedload option set in repository, applied to page, resync, single-message reload (K021). `lazy="raise"` on `reply_to`.
- **Envelope:** every WS frame `{type, <resource>: {...}}` via the Pydantic union; removal events carry ids only (`MemberLeft` precedent).
- **Frontend cache writes:** only via helpers in chats/messages.ts, never ad-hoc `setQueryData` in components.
- **Generated types:** after backend schema/event change run `npm run gen:api` to refresh schema.d.ts; `test_openapi.py` guards the override.
- **K016:** no comments in new code.

## No Analog Found
| File | Role | Reason |
|------|------|--------|
| Anchor-restore around row removal, new-messages pill, typing expiry timers | component | No existing scroll-anchoring or timer-expiry code; use RESEARCH prototype notes |

## Metadata
**Search scope:** backend/app, backend/tests, backend/migrations, frontend/src
**Files read:** ~25
**Date:** 2026-11-28
