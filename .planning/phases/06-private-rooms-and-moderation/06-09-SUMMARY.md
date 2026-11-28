---
phase: 06-private-rooms-and-moderation
plan: 09
subsystem: frontend
tags: [react, radix-tabs, tanstack-query, moderation, room-settings]
requires:
  - phase: 06-private-rooms-and-moderation
    provides: "plan 07 PUT/DELETE room, ban list and unban routes; plan 08 Manage room dialog, Members tab, moderation helpers, room.updated event type"
provides:
  - "Admins tab: current admins line, owner line, Remove admin by the D-01 matrix"
  - "Banned users tab: paged ban list, Unban, 24-hour local date, refetch on every open"
  - "Owner-only Settings tab: one-PUT save, Changes saved, room delete behind a confirmation with a landing notice"
  - "room.updated handling that replaces the room in the chat list for every view"
affects: [06-10, 06-11]
actuals:
  tokens: 8914
  tasks: 2
  commits: 4
plan_head_before: bb84e3692884a98d042a7bc7663e7f9498c6c88e
plan_head_after: aa90f192a61611de118d75284585f8238ff4ae7e
tech-stack:
  added: []
  patterns:
    - "tab query mounted inside Radix Tabs.Content refetches on every opening (staleTime 0)"
    - "mutation.reset() on field edit clears the saved and error lines without extra state"
key-files:
  created:
    - frontend/src/dates.ts
    - frontend/src/rooms/AdminsTab.tsx
    - frontend/src/rooms/BannedUsersTab.tsx
    - frontend/src/rooms/SettingsTab.tsx
  modified:
    - frontend/src/rooms/ManageRoomDialog.tsx
    - frontend/src/rooms/ManageRoomDialog.test.tsx
    - frontend/src/ws/events.ts
    - frontend/src/ws/events.test.ts
    - frontend/src/chats/useChats.ts
    - frontend/src/components/RightPanel.tsx
key-decisions:
  - "dropChat in chats/useChats.ts is the single chat-cache drop used by leave, delete and membership.revoked"
  - "Settings trigger and content render only for the owner; the server stays the authority (403)"
  - "Ban list is a plain table of 50-row pages, not virtualised"
requirements-completed:
  - UI-07
  - MOD-07
  - MOD-08
  - MOD-03
  - MOD-01
  - ROOM-08
  - ROOM-09
coverage:
  - id: D1
    description: "Admins tab shows the owner-first admins line, the owner line and Remove admin per the D-01 matrix"
    requirement: MOD-03
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#Admins tab"
        status: pass
    human_judgment: false
  - id: D2
    description: "Banned users tab lists bans with banner and local 24-hour time, unbans at once, pages by 50 and refetches on open"
    requirement: MOD-07
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#Banned users tab"
        status: pass
    human_judgment: false
  - id: D3
    description: "Owner saves name, description and visibility in one PUT and sees Changes saved or the refusal"
    requirement: ROOM-09
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#Settings tab"
        status: pass
    human_judgment: false
  - id: D4
    description: "Owner deletes the room after the confirmation and lands on the catalog with the notice"
    requirement: ROOM-08
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#Settings tab deletes after a confirmation and lands on the catalog with a notice"
        status: pass
    human_judgment: false
  - id: D5
    description: "room.updated replaces the room in the chat list so header, panel, sidebar and dialog title follow"
    requirement: ROOM-09
    verification:
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#replaces the room of the same chat in the chat list on room.updated"
        status: pass
    human_judgment: false
  - id: D6
    description: "Visual layout of the five-tab Manage room dialog in a browser"
    verification: []
    human_judgment: true
    rationale: "Layout adequacy is not asserted by jsdom tests"
duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 06 Plan 09: Admins, Banned users and Settings tabs Summary

**Manage room now holds Admins, Banned users (paged, unban, local 24-hour time) and an owner-only Settings tab with one-PUT save and confirmed room delete; room.updated patches the chat list so every view follows.**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T16:51:29Z
- **Completed:** 2026-11-28T16:55:30Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- Admins tab reads "Current admins: alice, bob, dave" owner first, then the owner line, then Remove admin per other admin by the D-01 matrix.
- Banned users tab: columns Username, Banned by, Date/time, Actions; "deleted user" for a null banner; Unban at once; "No banned users"; Load more by 50; refetch each time the tab opens.
- Settings tab (owner only): lowercased name, description, Public/Private radios, one PUT, "Changes saved." until the next edit, refusal under the form; Delete room confirmation with the permanent-deletion text and a landing notice.
- room.updated replaces the room in the chat list; dialog title and right panel follow without a notice.

## Task Commits

1. **Task 1 RED:** `da860df` (test) Admins and Banned users tests
2. **Task 1 GREEN:** `ce064b0` (feat) Admins and Banned users tabs, DATE_TIME
3. **Task 2 RED:** `1ba9bc5` (test) Settings, delete and room.updated tests
4. **Task 2 GREEN:** `aa90f19` (feat) Settings tab, room.updated, dropChat

## Files Created/Modified
- `frontend/src/dates.ts` - DATE_TIME formatter, "YYYY-MM-DD HH:mm" 24-hour in the browser zone
- `frontend/src/rooms/AdminsTab.tsx` - admins line, owner line, Remove admin
- `frontend/src/rooms/BannedUsersTab.tsx` - paged ban table with Unban
- `frontend/src/rooms/SettingsTab.tsx` - settings form and room delete
- `frontend/src/rooms/ManageRoomDialog.tsx` - Admins, Banned users and owner-only Settings tabs
- `frontend/src/ws/events.ts` - room.updated case, dropChat in membership.revoked
- `frontend/src/chats/useChats.ts` - dropChat
- `frontend/src/components/RightPanel.tsx` - LeaveRoom uses dropChat

## Decisions Made
- One shared dropChat for leave, delete and membership.revoked instead of a third copy of the three-line cache drop (K010).
- Saved and error lines come straight from the save mutation state; any field edit calls reset().

## Deviations from Plan

### Auto-fixed Issues

**1. [Scope - reuse] Extracted dropChat and touched RightPanel.tsx**
- **Found during:** Task 2
- **Issue:** The plan said SettingsTab does what LeaveRoom does; copying the cache drop would make three identical blocks (LeaveRoom, events.ts membership.revoked, SettingsTab).
- **Fix:** Added dropChat(queryClient, chatId) to chats/useChats.ts and used it in all three sites. RightPanel.tsx is outside the plan's files_modified list; its behavior is unchanged and RightPanel.test.tsx passes.
- **Files modified:** frontend/src/chats/useChats.ts, frontend/src/components/RightPanel.tsx, frontend/src/ws/events.ts
- **Commit:** aa90f19

---

**Total deviations:** 1 (reuse extraction, no behavior change)
**Impact on plan:** None on behavior; one extra file touched.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 10 can reuse DATE_TIME for the Private Rooms page.
- Plan 11 adds the Invitations tab between Banned users and Settings in ManageRoomDialog.

## Known Stubs
None.

## Verification
- `npm --prefix frontend test` 326 passed, `lint` and `build` exit 0, all dist label greps found, acceptance greps match.

## Self-Check: PASSED
- Created files present: dates.ts, AdminsTab.tsx, BannedUsersTab.tsx, SettingsTab.tsx.
- Commits da860df, ce064b0, 1ba9bc5, aa90f19 are ancestors of HEAD.

---
*Phase: 06-private-rooms-and-moderation*
*Completed: 2026-11-28*
