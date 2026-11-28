---
phase: 03-message-actions-and-history
reviewed: 2026-11-28T03:40:00Z
depth: standard
files_reviewed: 50
files_reviewed_list:
  - backend/app/api/dependencies.py
  - backend/app/api/v1/endpoints/chats.py
  - backend/app/api/v1/endpoints/messages.py
  - backend/app/api/v1/endpoints/rooms.py
  - backend/app/api/v1/endpoints/sessions.py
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
  - backend/tests/test_api/test_id_bounds.py
  - backend/tests/test_api/test_messages.py
  - backend/tests/test_openapi.py
  - backend/tests/test_realtime/test_hub.py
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
  warning: 3
  info: 1
  total: 4
  necessity: 0
status: issues_found
---

# Phase 3: Code Review Report

**Reviewed:** 2026-11-28T03:40:00Z
**Depth:** standard
**Files Reviewed:** 50
**Status:** issues_found

## Summary

Re-review after the round 1 and round 2 fixes. All recorded rulings were checked in the code and hold: the subscription pre-filter and `droppable` publish, the identity check in the reread `finally`, the stale-target clear in `save`, the `RowId`/`Seq` path types and `le=MAX_SEQ` on the cursors, and the delete-dialog reset on a chat switch. `frontend/src/api/schema.d.ts` was regenerated from the live OpenAPI document and matches. Authorization on edit, delete and history is scoped by `chat_id` and membership, and the reply quote join is bound to the same `chat_id`.

The open point from the rulings is confirmed as a defect: an offset above the BIGINT range answers 500 (WR-01). Two further issues remain in the code as it is now.

## Warnings

### WR-01: `skip` has no upper bound, a value of 2^63 or more answers 500

**File:** `backend/app/api/v1/endpoints/rooms.py:44`, `backend/app/api/v1/endpoints/sessions.py:15`
**Issue:** `skip: int = Query(0, ge=0)` is passed to `.offset(skip)` (`repositories/room.py:41`, `repositories/user_session.py:39`). Verified against the project's Postgres 18 through the backend container with the same SQLAlchemy and psycopg stack: `OFFSET 2**63-1` returns an empty page, `OFFSET 2**63` and `10**30` raise `psycopg.errors.NumericValueOutOfRange: bigint out of range` (`DataError`). The app has no handler for it, so `GET /api/v1/rooms/?skip=9223372036854775808` and `GET /api/v1/sessions/?skip=...` answer 500 for any signed-in user. This is the same class of defect as round 2 WR-01, left open on the offset parameter, and `test_id_bounds.py` has no case for it. The rule file also requires a validator with `ge=`/`le=` on every numeric query param.
**Fix:**
```python
from app.schemas.message import MAX_SEQ
skip: int = Query(0, ge=0, le=MAX_SEQ),
```
Apply it in both endpoints (or define one shared `Offset` alias next to `RowId` in `app/api/dependencies.py`), and add `("GET", "/api/v1/rooms/", {"skip": BIGINT_OVER})` and the sessions equivalent to `test_id_bounds.py` expecting 422.

### WR-02: A committed edit answers 500 when the message is deleted before the re-read

**File:** `backend/app/services/message.py:79-82` (also `:50-51`)
**Issue:** In `edit_message` the changed path commits, which releases the `FOR UPDATE` lock, and then reads the message again with `get_loaded`. A delete of the same message from the author's second tab that was waiting on that lock runs and commits in between, so `get_loaded` returns `None` and `assert loaded is not None` raises `AssertionError`. The client gets a 500 for an edit that was written, and no `message.updated` is published. The unchanged path is safe because it still holds the lock. The same bare `assert` in `send` guards a read of a row that the same transaction just wrote, so it can only fail on a chat deletion. An `assert` is also stripped under `python -O`, so it is not a reliable guard.
**Fix:**
```python
loaded = await message_repository.get_loaded(db, chat_id=chat_id, seq=seq)
if loaded is None:
    raise HTTPException(status_code=404, detail="This message no longer exists")
```
Use it in `edit_message`, and add a service test that deletes the row between the commit and the re-read.

### WR-03: Typing names of a chat that is not on screen are never pruned and show up stale when it is opened

**File:** `frontend/src/components/TypingLine.tsx:17-24`, `frontend/src/state/chatStore.ts:96-104`
**Issue:** The server relays `typing.started` for every chat the user is subscribed to, and `handleServerEvent` stores it for each one. `pruneTyping` runs only from the interval of a mounted `TypingLine` for that chat, so entries of all other chats keep their expired `expiresAt`. The component renders `typists` without checking `expiresAt`, and the interval first fires 1 s after mount. Opening a chat in which someone typed minutes ago therefore shows "alice is typing…" for up to a second, and the entries of chats the user never opens stay in the store for the life of the page. `TypingLine.test.tsx` does not cover mounting with an expired entry.
**Fix:** Prune on mount and on chat change, and drop expired entries when a new one is stored:
```tsx
useEffect(() => {
  useChatStore.getState().pruneTyping(chatId, Date.now());
}, [chatId]);
```
and in `noteTyping`, build `next` from `current.filter((typist) => typist.expiresAt > now)`. Add a test that mounts `TypingLine` with an entry whose `expiresAt` is in the past and expects an empty line.

## Info

### IN-01: Publish order of concurrent edits is not tied to commit order

**File:** `backend/app/services/message.py:79-90`, `frontend/src/chats/messages.ts:50-65`
**Issue:** After `commit`, each edit re-reads the row and publishes with no lock held. Two edits of one message from two tabs of the same author can commit as A then B, but publish as B then A, because the re-reads and publishes interleave. `patchMessage` overwrites unconditionally, so other clients can end on the older text until the next reconnect re-read. The window is narrow and rests on a judgment about timing, so it is Info.
**Fix:** Have `patchMessage` ignore an event whose `edited_at` is older than the cached message's, or publish before the commit lock is released.

---

_Reviewed: 2026-11-28T03:40:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
