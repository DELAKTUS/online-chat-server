---
phase: 03-message-actions-and-history
plan: 10
subsystem: ui
tags: [react, websocket, zustand, typing-indicator]
requires:
  - phase: 03-message-actions-and-history
    provides: typing relay and ClientMessage schema (plan 02), Composer edit mode (plan 08), message.deleted wiring in the chat store and events (plan 09)
provides:
  - typing state per chat in the chat store with a 6 s expiry
  - typing.started case and typist removal on message.created
  - TypingLine, a fixed-height gray line under the message list
  - sendTyping(chatId) over the open socket
  - Composer onTyping throttled to one call per 3 s, silent for blank text and edits
affects: [03-11]
actuals:
  tokens: 4703
  tasks: 2
  commits: 4
plan_head_before: cea46c37543086a4f9fe25a993fe2d01ad9de7c1
plan_head_after: aca685f4f08ff93ca1091fdce5f65fa87eeffe3e
tech-stack:
  added: []
  patterns: [typists held in the store with expiry and pruned by one interval that only runs while the list is non-empty, best-effort send that is never queued]
key-files:
  created:
    - frontend/src/components/TypingLine.tsx
    - frontend/src/components/TypingLine.test.tsx
  modified:
    - frontend/src/state/chatStore.ts
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/ws/socket.ts
    - frontend/src/ws/socket.test.ts
    - frontend/src/test-setup.ts
    - frontend/src/components/Composer.tsx
    - frontend/src/components/Composer.test.tsx
    - frontend/src/pages/ChatPage.tsx
key-decisions:
  - "Typists live in the chat store (typing: Record<chatId, Typist[]>) with an expiresAt each; one 1 s interval in TypingLine prunes them only while the list is non-empty"
  - "The empty TypingLine stays in the document at h-5 with aria-live polite and no status role, so the Reconnecting bar stays the only role status in ChatPage"
  - "sendTyping drops the frame unless the socket is open; typing is never queued or retried"
requirements-completed: [MSG-11]
duration: 2 min
completed: 2026-11-28
status: complete
---

# Phase 03 Plan 10: Typing Indicator Summary

**typing.started shows "alice is typing…" (up to three names in start order, then "Several people are typing…") in a fixed-height line under the list, and the composer sends at most one typing frame every 3 s while a new message holds text**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-28T03:02:35Z
- **Completed:** 2026-11-28T03:04:30Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments
- `noteTyping` appends a new typist or only moves `expiresAt` to now + 6 s, keeping start order; `clearTyping` and `pruneTyping` return the same state when nothing changes.
- `typing.started` calls `noteTyping`; `message.created` also clears its author in that chat when the author is known.
- `TypingLine` renders names as text nodes (a username `<b>x</b>` shows literally) in an `h-5 text-sm text-gray-500` line placed between `MessageList` and the Reconnecting bar.
- `sendTyping` sends `{"type":"typing","typing":{"chat_id"}}` typed as `ClientMessage`, only on an open socket; `FakeWebSocket` gained `OPEN`, `readyState` and `sent`.
- `Composer` calls `onTyping` from the change handler when not editing, the value is non-blank and 3000 ms have passed since the last call; ChatPage passes `sendTyping(chatId)`.

## Task Commits

1. **Task 1: Show who is typing in a fixed-height line under the list** - `f3341a1` (test), `cd87aa4` (feat)
2. **Task 2: Send throttled typing frames while composing a new message** - `2aab645` (test), `aca685f` (feat)

**Plan metadata:** docs commit follows this summary.

## Files Created/Modified
- `frontend/src/components/TypingLine.tsx`, `TypingLine.test.tsx` - the line, its expiry timer and tests
- `frontend/src/state/chatStore.ts` - typing state, TYPING_TTL_MS, Typist type
- `frontend/src/ws/events.ts`, `events.test.ts` - typing.started and message.created clearing
- `frontend/src/ws/socket.ts`, `socket.test.ts` - sendTyping and its guards
- `frontend/src/test-setup.ts` - FakeWebSocket OPEN, readyState, sent
- `frontend/src/components/Composer.tsx`, `Composer.test.tsx` - onTyping throttle
- `frontend/src/pages/ChatPage.tsx` - TypingLine placement and onTyping wiring

## Decisions Made
See key-decisions.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## Known Stubs
None.

## Human Check Not Run
Task 2's `<human-check>` (alice in two windows plus bob and carol on the compose stack, checking the line appears within about 2 s, clears after about 6 s or at once on send, and never shifts the list) was not run: no compose stack was started in this session. The behaviours are covered by unit tests with fake timers and a fake socket; layout stability is covered only by the fixed `h-5` class. Recorded in `.planning/WINDOWS.md` as unrun-verify.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Typing is complete on the client; plan 11 is next.
- The multi-window typing check should run before the phase is verified.

## Self-Check: PASSED
- `TypingLine.tsx` exists; commits `f3341a1`, `cd87aa4`, `2aab645`, `aca685f` are ancestors of HEAD.
- Acceptance greps: "Several people are typing…" in TypingLine.tsx (1), `typing.started` in events.ts (1), `TypingLine` in ChatPage.tsx (2), `export function sendTyping` in socket.ts (1), `onTyping` in Composer.tsx (3).
- `npm --prefix frontend test` (202 passed), `run lint` and `run build` exit 0; built bundle holds " is typing…", " are typing…" and "Several people are typing…".

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*
