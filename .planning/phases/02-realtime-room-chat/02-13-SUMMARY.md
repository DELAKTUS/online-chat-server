---
phase: 02-realtime-room-chat
plan: 13
subsystem: frontend-chat
tags: [react, react-virtuoso, tanstack-query, messages, routing]
requires:
  - phase: 02-realtime-room-chat
    provides: "GET /chats/{id}/messages (plan 04), chat list and sidebar (plan 10), public rooms catalog (plan 11)"
provides:
  - "messages cache helpers mergeMessages, fetchMessagePage, resyncMessages over [\"messages\", chatId]"
  - "ChatPage at /chats/:chatId with header, bottom-anchored message list, Load older, lost-access landing"
  - "LandingRedirect at / (last chat, first room, else catalog)"
affects: [02-15 composer, 02-16 live updates, 03 history paging]
actuals:
  tokens: 6700
  tasks: 2
  commits: 2
plan_head_before: 1c594f5e72940ddb6bfba2c741818a671507b046
plan_head_after: bc53288fc8abc52c85db1c731cc0e6d6051183ee
tech-stack:
  added: []
  patterns:
    - "one flat seq-sorted cache entry per chat instead of useInfiniteQuery"
    - "Virtuoso firstItemIndex derived from the oldest seq during render"
key-files:
  created:
    - frontend/src/chats/messages.ts
    - frontend/src/components/MessageList.tsx
    - frontend/src/components/MessageRow.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/pages/LandingRedirect.tsx
  modified:
    - frontend/src/App.tsx
    - frontend/src/App.test.tsx
    - frontend/src/chats/useChats.ts
    - frontend/src/components/Sidebar.tsx
  deleted:
    - frontend/src/pages/HomePage.tsx
key-decisions:
  - "firstItemIndex is derived from the oldest seq during render (adjust-state-in-render) so it lowers in the same render as the prepended data; only Load older changes the oldest seq"
  - "sortedRooms in useChats.ts is the single sidebar room order, shared by Sidebar and LandingRedirect"
  - "Lost access is declared from the chat list only when it is loaded and not fetching, so a join that navigates before the list refetch lands is not bounced"
requirements-completed: [MSG-06, MSG-08, MSG-10, UI-02, UI-08]
coverage:
  - id: D1
    description: "Chat route shows the room header with description in quotes and the latest 50 messages, oldest first"
    requirement: MSG-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#shows the room name with the description in quotes"
        status: pass
    human_judgment: false
  - id: D2
    description: "Rows read [HH:MM] Name: text with You, deleted user, line breaks and plain-text rendering; day separators between days"
    requirement: MSG-06
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#renders [HH:MM] Name: text with You and deleted user"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#keeps line breaks and renders markup as plain text"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#separates days with a centred date line"
        status: pass
    human_judgment: false
  - id: D3
    description: "Load older pages previous 50 by before_seq until has_more is false; open-chat catch-up by after_seq with dedupe by seq"
    requirement: MSG-10
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#pages older messages in with Load older until has_more is false"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#catches up from the newest seq after the first page and merges without duplicates"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#keeps one message per seq in ascending order"
        status: pass
    human_judgment: false
  - id: D4
    description: "403/404 or a chat missing from the loaded list lands on /public-rooms with the no-access notice; landing at / follows D-18"
    requirement: MSG-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#lands on the catalog with a notice after a 403 on the messages"
        status: pass
      - kind: unit
        ref: "frontend/src/App.test.tsx#opens the stored last chat when it is still in the list"
        status: pass
    human_judgment: false
  - id: D5
    description: "Centre column fills the height, list anchored at the bottom and scrolling inside it, dense flat look in a real browser"
    requirement: UI-02
    verification: []
    human_judgment: true
    rationale: "jsdom has no layout; scroll anchoring and flex height are only visible in a browser"
duration: 5min
completed: 2026-11-28
status: complete
---

# Phase 02 Plan 13: Chat Page and Landing Summary

**Room chat route with a bottom-anchored Virtuoso history list, Load older paging by before_seq, after_seq catch-up merged by seq, classic "[HH:MM] Name: text" rows, a lost-access landing, and the D-18 landing at /.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-27T22:48:38Z
- **Completed:** 2026-11-27T22:53:30Z
- **Tasks:** 2
- **Files modified:** 12 (6 created, 5 modified, 1 deleted)

## Accomplishments
- `/chats/:chatId` shows "# name" with the description in quotes and the latest 50 messages; the loader always ends with an `after_seq` catch-up so a message committed during the first page is not lost (Pitfall 3).
- Rows are plain text (React child, `whitespace-pre-wrap`), own rows say "You", null author reads "deleted user", day separators sit between days, time title carries the full date.
- Load older prepends the previous 50 and disappears once `has_more` is false; the merge is unique and sorted by seq.
- A 403/404, or a loaded chat list without the chat, lands on `/public-rooms` with "You no longer have access to this room".
- `/` and sign-in open the stored last chat, else the first room in sidebar order, else the catalog; `HomePage` is removed.

## Task Commits

1. **Task 1: Chat page with the message list, Load older and the lost-access landing** - `e6f6a96` (feat)
2. **Task 2: Landing on sign-in and at /** - `bc53288` (feat)

**Plan metadata:** docs commits follow (summary, then state and roadmap).

## Files Created/Modified
- `frontend/src/chats/messages.ts` - mergeMessages, fetchMessagePage, resyncMessages, HttpError, messagesKey
- `frontend/src/pages/ChatPage.tsx` - route, header, messages query, lost-access landing, last-chat memory
- `frontend/src/components/MessageList.tsx` - Virtuoso list, Load older header, day separators
- `frontend/src/components/MessageRow.tsx` - one-line row
- `frontend/src/pages/LandingRedirect.tsx` - D-18 landing
- `frontend/src/pages/ChatPage.test.tsx` - 10 tests
- `frontend/src/App.tsx`, `frontend/src/App.test.tsx` - routes and landing tests
- `frontend/src/chats/useChats.ts`, `frontend/src/components/Sidebar.tsx` - shared `sortedRooms`

## Decisions Made
- One flat seq-sorted cache entry per chat, not `useInfiniteQuery` (as planned; deviation from the .claude/CLAUDE.md note).
- `firstItemIndex` is derived from the oldest seq during render instead of a counter bumped after the fetch: the cache update reaches the component on a later tick than a local setState, which would lower the index before the rows arrive.
- Lost access from the chat list is only declared when the list is loaded and not refetching, because the join flow navigates before its list invalidation finishes.
- The empty composer block the plan names is not rendered; plan 15 adds it with its content (an empty node is dead markup).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - K010 duplicate logic] Shared room order helper**
- **Found during:** Task 2
- **Issue:** LandingRedirect needs the sidebar order (D-27); copying the comparator from Sidebar would duplicate it.
- **Fix:** Extracted `sortedRooms` into `useChats.ts` (two call sites) and used it in Sidebar.
- **Files modified:** frontend/src/chats/useChats.ts, frontend/src/components/Sidebar.tsx (not in the plan's file list)
- **Verification:** Sidebar tests and full suite pass (89 tests)
- **Committed in:** bc53288

**2. [Rule 3 - Blocking] jsdom lacks Element.scrollBy**
- **Found during:** Task 1
- **Issue:** Virtuoso calls `scrollBy` on prepend, throwing in jsdom and unmounting the tree.
- **Fix:** Stubbed `HTMLElement.prototype.scrollBy` in ChatPage.test.tsx.
- **Committed in:** e6f6a96

---

**Total deviations:** 2 auto-fixed (1 duplicate-logic, 1 blocking)
**Impact on plan:** No scope creep.

## K020 Mutations

| Mutation | Result |
|----------|--------|
| remove the `resyncMessages` catch-up in the ChatPage queryFn | "catches up from the newest seq..." red |
| mergeMessages without dedupe | "catches up..." and "keeps one message per seq..." red |
| day separator disabled | "separates days..." red |
| LandingRedirect ignores the stored chat | "opens the stored last chat..." red |

All files restored after each mutation.

## Issues Encountered
- A `git add` with a path already staged for deletion aborted the second commit's add; the commit held only the deletion and was amended (unpushed) to include all files.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plans 15 and 16 merge into `["messages", chatId]` through `mergeMessages` and `resyncMessages`; the composer block slots under the list in ChatPage.
- Scroll and layout in a real browser are not exercised by jsdom (coverage D5 needs a human or the Playwright pass).

## Self-Check: PASSED

- Created files exist: messages.ts, MessageList.tsx, MessageRow.tsx, ChatPage.tsx, ChatPage.test.tsx, LandingRedirect.tsx; HomePage.tsx removed
- Commits e6f6a96 and bc53288 are ancestors of HEAD
- Acceptance: `dangerouslySetInnerHTML` count in MessageRow is 0; `ChatPage` and `LandingRedirect` appear in App.tsx; full suite 89 passed, lint and build clean

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*
