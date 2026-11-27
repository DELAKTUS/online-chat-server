---
phase: 02-realtime-room-chat
plan: 15
subsystem: ui
tags: [react, zustand, composer, optimistic-send, tanstack-query]
requires:
  - phase: 02-realtime-room-chat
    provides: ChatPage, MessageList, mergeMessages, resyncMessages, generated API types
provides:
  - Composer with Enter/Shift+Enter/IME rules and a UTF-8 byte counter capped at 3,072
  - useChatStore with pending sends by chat id (addPending, setPendingStatus, removePending)
  - mergeIntoCache that merges by seq and reconciles pending rows by client_msg_id
  - Optimistic send with "sending", "Not sent" and Retry on the same client_msg_id
affects: [02-16, 03-message-actions, 05-attachments]
actuals:
  tokens: 14000
  tasks: 2
  commits: 2
plan_head_before: b61755bc9a0db9879f459dff22acd4afaf11ec15
plan_head_after: eedecb8ec6dcf31ad0eab3820769dfb062c26cd3
tech-stack:
  added: []
  patterns: ["pending rows live in a zustand store and render after the seq-sorted rows; reconciliation by client_msg_id inside the one cache-merge function"]
key-files:
  created: [frontend/src/components/Composer.tsx, frontend/src/components/Composer.test.tsx, frontend/src/state/chatStore.ts]
  modified: [frontend/src/pages/ChatPage.tsx, frontend/src/pages/ChatPage.test.tsx, frontend/src/components/MessageList.tsx, frontend/src/components/MessageRow.tsx, frontend/src/chats/messages.ts]
key-decisions:
  - "client_msg_id is a v4 UUID built from crypto.getRandomValues so sends work over plain http on a LAN address"
  - "mergeIntoCache takes an optional hasOlder so Load older reuses it; the first-page load also goes through it, so a stale failed row is reconciled after the cache was garbage collected"
  - "MessageRow renders confirmed and pending rows from one union prop; pending rows show no time"
requirements-completed: [MSG-01, MSG-10, UI-02]
coverage:
  - id: D1
    description: "Composer sends on Enter and Send, newline on Shift+Enter, no send during IME composition, placeholder text"
    requirement: MSG-01
    verification:
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#Composer"
        status: pass
    human_judgment: false
  - id: D2
    description: "Byte counter from 90 % of 3,072 bytes, red counter and disabled Send above the limit, emoji counted as bytes"
    requirement: MSG-01
    verification:
      - kind: unit
        ref: "frontend/src/components/Composer.test.tsx#counts bytes, not characters"
        status: pass
    human_judgment: false
  - id: D3
    description: "Pending row shows at once after confirmed rows and is replaced, never duplicated, on the 201"
    requirement: MSG-10
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage sending"
        status: pass
    human_judgment: false
  - id: D4
    description: "Failed send keeps a Not sent row with Retry on the same client_msg_id; 409 and any resync reconcile the stored message"
    requirement: MSG-10
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#resyncs after a 409 on retry"
        status: pass
    human_judgment: false
  - id: D5
    description: "Composer block sits under the list, outside the scrolling area"
    requirement: UI-02
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#puts the composer under the list"
        status: pass
    human_judgment: false
duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 15: Composer and Optimistic Sends Summary

**Composer with Enter/IME rules and a 3,072-byte UTF-8 counter, plus zustand-held pending rows reconciled by client_msg_id on 201, 409 resync and any resync page**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-27T22:57:46Z
- **Completed:** 2026-11-27T23:02:30Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- Composer: Enter sends, Shift+Enter breaks the line, IME Enter (isComposing or keyCode 229) does not send, Send disabled for blank or over 3,072 bytes
- Counter from 90 % of the limit; red counter and "Message is too long (max 3 KB)" above it; 768 emoji (3,072 bytes) still sends
- Pending sends in useChatStore, rendered after the confirmed rows as "You" rows with grey "sending" or red "Not sent" plus Retry
- mergeIntoCache is the single cache-merge step (201, resync, first page, Load older) and drops pending rows whose client_msg_id arrived

## Task Commits

1. **Task 1: Composer bar** - `2467e77` (feat)
2. **Task 2: Optimistic pending rows** - `eedecb8` (feat)

**Plan metadata:** docs commit (complete plan)

## Files Created/Modified
- `frontend/src/components/Composer.tsx` - textarea, Send, byte counter, key handling
- `frontend/src/state/chatStore.ts` - pending sends by chat id
- `frontend/src/chats/messages.ts` - mergeIntoCache with pending reconciliation
- `frontend/src/pages/ChatPage.tsx` - send, retry, v4 client_msg_id, composer under the list
- `frontend/src/components/MessageList.tsx` - pending rows after confirmed rows, keyed by client_msg_id
- `frontend/src/components/MessageRow.tsx` - one row component for confirmed and pending

## Decisions Made
See key-decisions. The first-page load also reconciles through mergeIntoCache so a failed row whose message was actually stored does not stay "Not sent" after the cache was dropped.

## K020 Mutations
- Count characters instead of bytes: 2 Composer tests red
- Key pending rows by text: "keeps two pending rows with the same text apart" red (duplicate key error)
- Skip removePending in mergeIntoCache: 5 ChatPage sending tests red

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Composer and list shared one React key**
- **Found during:** Task 2
- **Issue:** `key={chatId}` on both MessageList and Composer in one fragment produced a duplicate-key warning
- **Fix:** Composer key is `composer-${chatId}`
- **Files modified:** frontend/src/pages/ChatPage.tsx
- **Verification:** the same-text test asserts console.error is never called
- **Committed in:** eedecb8

**Total deviations:** 1 auto-fixed (1 bug). **Impact:** none on scope.

## Issues Encountered
None

## Known Stubs
None

## Next Phase Readiness
Plan 16 can add socket status and revocation notices to useChatStore and call mergeIntoCache for message.created events.

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*

## Self-Check: PASSED
