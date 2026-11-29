---
phase: 08-account-deletion-and-release-readiness
plan: 09
subsystem: ui
tags: [react, tanstack-query, websocket, vitest]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: user.deleted ServerEvent with user.id (plan 04) and the deleted-user labels in the UI (plan 08 and earlier phases)
provides:
  - case "user.deleted" in handleServerEvent patching messages, members, chat-list, friend-requests, user-bans and room-bans caches with no request
affects: [08-verification, readme, release-readiness]

actuals:
  tokens: 4385
  tasks: 2
  commits: 4

plan_head_before: e323c17e1c3f68031c82d6087a25f32d19475564
plan_head_after: 230bdc229724f6b3ee44af34f9cea51cd64fec9c

tech-stack:
  added: []
  patterns:
    - "id-keyed filter and null-out cache patches, so a repeated event changes nothing"

key-files:
  created: []
  modified:
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/rooms/ManageRoomDialog.test.tsx
    - frontend/src/pages/ContactsPage.test.tsx

key-decisions:
  - "Room-ban totals drop by the number of removed rows across all loaded pages and are written to every page, so getNextPageParam keeps reading a consistent total"
  - "No refetch or invalidation in the user.deleted case; the event id is all the patch needs"

patterns-established:
  - "Rendered tests drive handleServerEvent on the page's own QueryClient and assert the fetch call count is unchanged"

requirements-completed: [AUTH-11]

duration: 4min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "On user.deleted cached messages and reply quotes by the user get author_id and author null; an open room row reads deleted user"
    requirement: AUTH-11
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#anonymises their messages and the quotes of them in every cached chat"
        status: pass
      - kind: integration
        ref: "frontend/src/pages/ChatPage.test.tsx#relabels a message author as deleted user the moment user.deleted arrives"
        status: pass
    human_judgment: false
  - id: D2
    description: "The user leaves every member list; the dialog with them becomes read-only with no partner, showing the notice and the deleted user (read-only) header"
    requirement: AUTH-11
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#freezes the dialog with them and leaves every other chat row as it was"
        status: pass
      - kind: integration
        ref: "frontend/src/pages/ChatPage.test.tsx#freezes an open dialog with a deleted partner and names them deleted user"
        status: pass
      - kind: integration
        ref: "frontend/src/pages/ContactsPage.test.tsx#drops a friend at once when their account is deleted"
        status: pass
    human_judgment: false
  - id: D3
    description: "Friend requests, user bans and room-ban rows of the user leave their caches; room bans they issued show deleted user as the banner"
    requirement: AUTH-11
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#room bans"
        status: pass
      - kind: integration
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#shows deleted user as the banner at once when the banner's account is deleted"
        status: pass
      - kind: integration
        ref: "frontend/src/pages/ContactsPage.test.tsx#drops a pending request at once when its sender's account is deleted"
        status: pass
    human_judgment: false
  - id: D4
    description: "Applying user.deleted twice leaves the caches as after once and issues no request"
    requirement: AUTH-11
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#leaves the same state when applied twice and sends no request"
        status: pass
    human_judgment: false
---

# Phase 8 Plan 09: user.deleted client handler Summary

**`user.deleted` case in `handleServerEvent` that anonymises messages and quotes, drops the user from members, requests and bans, and freezes their dialog, all from cache with no request.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-29T09:55:20Z
- **Completed:** 2026-11-29T09:59:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- One event relabels the deleted user as "deleted user" in every open tab: message rows, reply quotes, the dialog header, PAST DIALOGS, Contacts friends and the Banned users tab banner.
- The patch is id-keyed filters and null-outs, so a repeat changes nothing and nothing is refetched or invalidated.
- Mutation checks (K020): dropping the `banned_by_user` null-out fails the rendered ban test and the room-bans cache test; dropping the friend-requests filter fails the rendered incoming-request test and the requests cache test.

## Task Commits

1. **Task 1: open chat relabels and freezes the dialog** - `542b463` (test), `c5a6487` (feat)
2. **Task 2: Contacts, requests and ban lists, idempotent** - `e86a85c` (test), `230bdc2` (feat)

**Plan metadata:** docs commit follows (SUMMARY, STATE, ROADMAP, REQUIREMENTS)

## Files Created/Modified
- `frontend/src/ws/events.ts` - `case "user.deleted"`
- `frontend/src/ws/events.test.ts` - cache patch, room-ban and idempotence tests
- `frontend/src/pages/ChatPage.test.tsx` - rendered room row and frozen dialog
- `frontend/src/rooms/ManageRoomDialog.test.tsx` - rendered Banned users banner
- `frontend/src/pages/ContactsPage.test.tsx` - rendered friends and incoming request drops

## Decisions Made
- Room-ban `total` is reduced by the rows removed across all pages and written to every page.
- The friend-removal Contacts test already passes after Task 1 (chat-list patch), as the plan states; the incoming-request test is the one that proves the Task 2 filter.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. `npx biome` from the repo root reports a nested-root configuration error; running `./node_modules/.bin/biome` inside `frontend` (what `npm run lint` does) works.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- AUTH-11 client side complete; remaining Phase 8 plans (10-12) are independent of this handler.

## Self-Check: PASSED

- `frontend/src/ws/events.ts` contains `case "user.deleted"` (1) and `"bans"` (1); test files mention `user.deleted` (2, 1, 2).
- Commits 542b463, c5a6487, e86a85c, 230bdc2 are ancestors of HEAD.
- `npm test` 535 passed, `biome check .` clean, `npm run build` succeeds.

---
*Phase: 08-account-deletion-and-release-readiness*
*Completed: 2026-11-29*
