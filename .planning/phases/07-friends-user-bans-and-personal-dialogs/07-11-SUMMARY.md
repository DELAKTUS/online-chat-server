---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 11
subsystem: ui
tags: [react, tanstack-query, websocket, friends, user-bans, contacts]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: Contacts page with the request form and request lists (plan 10), friend, user-ban and chat-list endpoints and friendship and user_ban events (plans 01-09)
provides:
  - Friends block on /contacts read from the chat-list cache through sortedDialogs, with presence, Message, Remove friend and Ban user
  - BanUserDialog and RemoveFriendDialog confirmations reusable by the sidebar and the member menu
  - Banned users block with Ban by username and an immediate Unban
  - friendship.created, friendship.deleted, user_ban.created and user_ban.deleted event cases and a user-bans reconnect refetch
affects: [07-12, 07-14, contacts, friends, user-bans]

actuals:
  tokens: 8400
  tasks: 2
  commits: 4
plan_head_before: 073c09c4277f90dedf946642cd7ecc0c7bb215f1
plan_head_after: a9d0306

tech-stack:
  added: []
  patterns:
    - "friends are the can_post dialog rows of the chat-list cache, no separate friends query"
    - "confirmation dialogs own their mutation and never patch caches; server events do"

key-files:
  created:
    - frontend/src/contacts/BanUserDialog.tsx
    - frontend/src/contacts/RemoveFriendDialog.tsx
  modified:
    - frontend/src/chats/useChats.ts
    - frontend/src/pages/ContactsPage.tsx
    - frontend/src/pages/ContactsPage.test.tsx
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/ws/socket.ts
    - frontend/src/ws/socket.test.ts

key-decisions:
  - "The Ban by username path confirms with the same Ban bob? dialog as every other ban entry point"
  - "friendship.created stores the partner as {id, username} on the dialog row and sends the status to the presence store"
  - "Friends rows sort by username like the sidebar; request and ban lists keep server order"

patterns-established:
  - "Dialog components take a nullable target and close through onClose, resetting their mutation on close"

requirements-completed: [FRND-01, FRND-05, FRND-06, FRND-08]

coverage:
  - id: D1
    description: "The Friends block lists can_post dialogs by username with presence and the suffix, and Message opens the dialog"
    requirement: FRND-01
    verification:
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage friends"
        status: pass
    human_judgment: false
  - id: D2
    description: "Remove friend confirms with the decided text and deletes the friendship, and friendship events keep the list live"
    requirement: FRND-05
    verification:
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage friends"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#handleServerEvent friendships"
        status: pass
    human_judgment: false
  - id: D3
    description: "Ban user confirms from Friends rows, Incoming rows and the Ban by username form and keeps the dialog open on a refusal"
    requirement: FRND-06
    verification:
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage ban user"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage banned users"
        status: pass
    human_judgment: false
  - id: D4
    description: "Banned users lists bans with Unban acting at once, live through user_ban events and a reconnect refetch"
    requirement: FRND-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/ContactsPage.test.tsx#ContactsPage banned users"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#handleServerEvent user bans"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts#on open also invalidates the user bans"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-29
status: complete
---

# Phase 07 Plan 11: Friends, Ban and Unban on the Contacts Page Summary

**Contacts page lists friends from the chat-list cache with presence, and removes, bans and unbans behind the decided confirmations, kept live by friendship and user_ban events**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-29T00:38:59Z
- **Completed:** 2026-11-29T00:42:30Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments
- Friends block between the form and Incoming requests, sorted by username, with the Phase 4 presence marker and suffix, Message, Remove friend and Ban user
- One BanUserDialog for the page, with the sidebar and the member menu to reuse it, and a RemoveFriendDialog; both keep the dialog open with the server text on failure
- Banned users block last, with Ban by username above rows of username, ban time and Unban; Unban needs no confirmation
- friendship.created upserts the dialog row and seeds presence, friendship.deleted makes it read-only, user_ban events patch the bans cache, and a reconnect refetches it

## Task Commits

1. **Task 1: Friends, Remove friend and Ban user** - `d8b1527` (test), `5565ab3` (feat)
2. **Task 2: Banned users, Ban by username and Unban** - `d960eaa` (test), `a9d0306` (feat)

**Plan metadata:** docs commit (SUMMARY, STATE, ROADMAP, REQUIREMENTS)

## Files Created/Modified
- `frontend/src/chats/useChats.ts` - sortedDialogs, dm rows by partner username, null partners last
- `frontend/src/contacts/BanUserDialog.tsx` - the one ban confirmation, POST /api/v1/user-bans/
- `frontend/src/contacts/RemoveFriendDialog.tsx` - remove-friend confirmation, DELETE /api/v1/friends/{user_id}
- `frontend/src/pages/ContactsPage.tsx` - Friends and Banned users blocks, Ban user on Incoming rows
- `frontend/src/ws/events.ts` - four event cases
- `frontend/src/ws/socket.ts` - user-bans invalidated on reopen
- test files for the page, events and socket

## Decisions Made
- Ban by username confirms like every other ban entry point (RESEARCH A16)
- The page-level "orders the blocks" test grew a fourth heading in Task 2 instead of asserting a block that Task 1 had not built

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- BanUserDialog and RemoveFriendDialog are ready for the sidebar (plan 12) and the member menu (plan 14)

## Self-Check: PASSED

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
