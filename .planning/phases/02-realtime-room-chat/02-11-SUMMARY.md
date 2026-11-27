---
phase: 02-realtime-room-chat
plan: 11
subsystem: frontend
tags: [react, tanstack-query, useInfiniteQuery, react-router, catalog, search]
requires:
  - phase: 02-realtime-room-chat
    provides: "CatalogRoom generated types, GET /api/v1/rooms/ and POST /api/v1/rooms/{chat_id}/join, useChats key [\"chat-list\"]"
provides:
  - "PublicRoomsPage at /public-rooms: catalog with member counts, Load more, Join/Open, banned state, debounced search, navigation-state notice"
affects: [02-12, 02-13, 02-14]
actuals:
  tokens: 6000
  tasks: 2
  commits: 2
plan_head_before: 3d26e63d649feb7b0932f77723e2857f5a9d31da
plan_head_after: 4c856224aef2723160605773fff5a3e8a7b5a893
commits: 2
tech-stack:
  added: []
  patterns:
    - "Offset catalog via useInfiniteQuery keyed by the settled query, next skip = skip + 50 while below total"
    - "Debounce by effect-scoped setTimeout feeding the query key"
key-files:
  created:
    - frontend/src/pages/PublicRoomsPage.tsx
    - frontend/src/pages/PublicRoomsPage.test.tsx
  modified:
    - frontend/src/App.tsx
key-decisions:
  - "Next page param is skip + 50 while skip + 50 < total, not skip + response size, so the request matches the 50-row page contract"
  - "One join mutation for the page; the row error is shown where join.variables equals that row's chat_id"
requirements-completed: [ROOM-02, ROOM-03, ROOM-04, UI-02]
duration: 2 min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 11: Public Rooms Page Summary

**Public Rooms catalog at /public-rooms with member counts, 50-per-page Load more, Join/Open/banned rows, 300 ms debounced search and the lost-access notice from navigation state**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-27T22:44:19Z
- **Completed:** 2026-11-27T22:46:23Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- Each room renders as "# name", description and "Members: N"; members get an Open link, others a Join button, banned rooms a disabled Join plus "You are banned from this room".
- Join posts to the join endpoint, invalidates `["chat-list"]` and opens `/chats/{id}`; a refused join shows the server text on that row only.
- Search box (`aria-label="Search rooms"`, maxLength 100) trims input and updates the `["catalog", q]` key after 300 ms; empty states read "No public rooms yet" and "No rooms match your search".
- A `notice` in navigation state shows in a `role="status"` line at the top.

## Task Commits

1. **Task 1: Catalog list with member counts, Load more, Join and Open** - `9e01696` (feat)
2. **Task 2: Debounced catalog search** - `4c85622` (feat)

## Files Created/Modified
- `frontend/src/pages/PublicRoomsPage.tsx` - catalog page
- `frontend/src/pages/PublicRoomsPage.test.tsx` - 11 tests, fetch mocked by URL, fake timers for the debounce
- `frontend/src/App.tsx` - `/public-rooms` route under RequireAuth and AppLayout

## Decisions Made
- Next page param uses the fixed page size rather than the response `size`.
- Descriptions render as React text only (T-02-32); search is debounced and capped at 100 characters (T-02-33).

## Deviations from Plan

None - plan executed exactly as written.

K020 proof: Open-vs-Join, banned disabling, banned text, debounce timer, trim, maxLength and the no-match text were each mutated in the component and each mutation turned a named test red.

## Issues Encountered
- Under fake timers `findByText` never settles; the no-match test uses `vi.waitFor`, which advances the fake clock.

## Known Stubs

None.

## Threat Flags

None.

## Next Phase Readiness
- Catalog and notice landing are ready for the chat route plans (D-38 redirect target).

## Self-Check: PASSED

- frontend/src/pages/PublicRoomsPage.tsx and its test exist; commits 9e01696 and 4c85622 are on the branch.
- `npm --prefix frontend test` 72 passed, lint and build clean.
