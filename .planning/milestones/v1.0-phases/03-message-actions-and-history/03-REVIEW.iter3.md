---
phase: 03-message-actions-and-history
reviewed: 2026-11-28T00:00:00Z
depth: standard
files_reviewed: 44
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
  warning: 2
  info: 2
  total: 4
status: issues_found
---

# Phase 3: Code Review Report

**Depth:** standard
**Status:** issues_found

## Summary
The fixes from the first round hold. I found two real defects and two minor ones. No structural findings were provided. I did not read `necessity-review.md`, so I did no necessity assessment and the frontmatter has no `necessity:` key.

## Warnings

### WR-01: Out-of-range `seq`, `before_seq` and `after_seq` return 500

**File:** `backend/app/api/v1/endpoints/messages.py:28,39,50,51` (also `chat_id: int` on lines 16, 26, 38, 49)
**Issue:** These params only have `ge=`, with no upper bound. The psycopg dialect renders the binds as `messages.seq = %(seq_1)s::BIGINT`; I confirmed this by compiling the statement. A value above 2^63 (for example `/chats/1/messages/99999999999999999999`, or `?before_seq=…`) is dumped as numeric and fails the cast with a DB `DataError`. The same happens for `chat_id` above 2^31 against `::INTEGER`. The app has no `DataError` handler (grep found none), so the response is a 500. The rule file requires `ge=`/`le=` on every numeric param, and `TypingTarget.chat_id` already carries `le=2147483647`.
**Fix:**
```python
seq: int = Path(ge=1, le=9223372036854775807)
before_seq: int | None = Query(None, ge=1, le=9223372036854775807)
after_seq: int | None = Query(None, ge=0, le=9223372036854775807)
chat_id: int = Path(ge=1, le=2147483647)
```
Add `le=9223372036854775807` to `MessageCreate.reply_to_seq` too. That body field is not a 500 today, because the `>= seq` pre-check returns 422 first. Add a test for each bound.

### WR-02: A pending delete confirmation survives a chat switch and deletes the wrong message

**File:** `frontend/src/pages/ChatPage.tsx:46-53,174-185`
**Issue:** `target` is reset when `chatId` changes (lines 47-51), but `deleting` is not. `ChatPage` stays mounted across `/chats/:chatId` changes, and the `ConfirmDialog` has no `key`. If the route changes while the dialog is open, for example browser Back or Forward (a modal does not block history navigation), the dialog stays open holding the old chat's `seq`. Confirming then runs `remove.mutate(deleting)` with the new `chatId`. That sends `DELETE /chats/{new}/messages/{old seq}`. If the user's own message has that seq in the new chat, it is deleted: unrelated, irreversible data loss. Otherwise the user gets a confusing 404 or 403.
**Fix:** Reset it together with `target`:
```tsx
if (targetChatId !== chatId) {
  setTargetChatId(chatId);
  setTarget(null);
  setDeleting(null);
}
```
Also call `remove.reset()` there.

## Info

### IN-01: `TypingLine` shows expired typists for up to a second on mount

**File:** `frontend/src/components/TypingLine.tsx:14-28`
**Issue:** Typists are pruned only by a 1 s interval that exists while the line is mounted and `active`. When the user returns to a chat whose typing entries expired while it was unmounted, the stale "X is typing…" renders until the first tick. The render does not filter on `expiresAt`. Entries for chats the user never reopens also stay in the store.
**Fix:** Prune once at effect start, before `setInterval`, with `useChatStore.getState().pruneTyping(chatId, Date.now())`. Filtering `expiresAt > Date.now()` inside `label`'s input would also remove the first-frame flash.

### IN-02: `resyncMessages` takes its cursor from the cache, not from the page

**File:** `frontend/src/chats/messages.ts:94-106`
**Issue:** The next `after_seq` is `cache.items.at(-1)?.seq`. `mergeIntoCache` drops seqs listed in `deleted`. If a whole page (`has_more` true) consists of seqs deleted while it was in flight, the cache's last seq does not advance and the loop refetches the same page forever. This needs about `PAGE_SIZE` deletes during one fetch, so it is practically unreachable, but the loop has no progress guarantee.
**Fix:** Keep a local cursor: `let after = cache.items.at(-1)?.seq ?? 0;`, then after each page `after = page.items.at(-1)?.seq ?? after`, and stop when `page.items.length === 0`.

---

_Reviewed: 2026-11-28_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
