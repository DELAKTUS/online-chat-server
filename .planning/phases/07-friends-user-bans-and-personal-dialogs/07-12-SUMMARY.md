---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 12
subsystem: ui
tags: [react, radix, sidebar, presence, friends, user-bans]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: sortedDialogs, BanUserDialog and RemoveFriendDialog (plan 11), chat-list cache kept live by friendship events
provides:
  - Sidebar CONTACTS rows (presence glyph, username, unread count) linking to the dialog, each with a Contact actions menu
  - Sidebar PAST DIALOGS group of read-only dialogs, hidden when empty
  - PresenceMarker hideSuffix variant that keeps the status word for screen readers only
affects: [07-14, sidebar, contacts]

actuals:
  tokens: 4800
  tasks: 2
  commits: 4
plan_head_before: febd092e846ed2f12b73bafcb42b1f02dc7ad07f
plan_head_after: 0c3b5ee33e64cc7ff749823e50c852b10a7ca096

tech-stack:
  added: []
  patterns:
    - "ChatLink wraps the NavLink plus unread suffix shared by room and dialog rows"
    - "Dropdown items record the chosen action and run it in onCloseAutoFocus so a dialog opens outside the menu"

key-files:
  created: []
  modified:
    - frontend/src/components/Sidebar.tsx
    - frontend/src/components/PresenceMarker.tsx
    - frontend/src/components/Sidebar.test.tsx

key-decisions:
  - "RoomLink and the dialog rows share one ChatLink instead of a third copy of the unread suffix"
  - "Contact menu reuses the MessageActionsMenu deferred-action pattern, kept local to Sidebar.tsx"
  - "Search treats a deleted partner as the text deleted user"

requirements-completed: [FRND-01, NOTF-02, PRES-01, FRND-05, FRND-06, FRND-07]

coverage:
  - id: D1
    description: "CONTACTS lists friends alphabetically with presence glyph, unread count and a hidden status word; No contacts yet when empty"
    requirement: FRND-01
    verification:
      - kind: unit
        ref: "frontend/src/components/Sidebar.test.tsx#Sidebar contacts"
        status: pass
    human_judgment: false
  - id: D2
    description: "PAST DIALOGS lists read-only dialogs with deleted partners last, hidden when empty, and rows move live with the chat-list cache"
    requirement: FRND-07
    verification:
      - kind: unit
        ref: "frontend/src/components/Sidebar.test.tsx#Sidebar contacts"
        status: pass
    human_judgment: false
  - id: D3
    description: "Search filters both groups by username case-insensitively"
    requirement: FRND-01
    verification:
      - kind: unit
        ref: "frontend/src/components/Sidebar.test.tsx#Sidebar contacts filters both groups"
        status: pass
    human_judgment: false
  - id: D4
    description: "Contact actions menu opens the Remove friend and Ban user confirmations and sends the DELETE and POST"
    requirement: FRND-05
    verification:
      - kind: unit
        ref: "frontend/src/components/Sidebar.test.tsx#Sidebar contact menu"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 12: Sidebar Contacts and Past Dialogs Summary

**Sidebar CONTACTS with presence and unread, PAST DIALOGS for read-only dialogs, and a Radix contact menu to remove or ban a friend**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-29T00:43:00Z
- **Completed:** 2026-11-29T00:46:16Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- CONTACTS rows come from the chat-list cache (can_post dialogs), so no extra request and friendship events move rows live
- PAST DIALOGS shows read-only dialogs without a presence glyph, deleted partners last
- Contact actions menu per friend opens the plan-11 confirmations; the dialogs render once at Sidebar level

## Task Commits

1. **Task 1: CONTACTS and PAST DIALOGS rows** - `2abbde9` (test), `64cbddd` (feat)
2. **Task 2: Contact menu** - `f815795` (test), `0c3b5ee` (feat)

## Files Created/Modified
- `frontend/src/components/Sidebar.tsx` - ChatLink, CONTACTS and PAST DIALOGS groups, ContactActionsMenu, dialogs
- `frontend/src/components/PresenceMarker.tsx` - hideSuffix moves the status word into sr-only
- `frontend/src/components/Sidebar.test.tsx` - contacts, past dialogs, search, live move and menu tests

## Decisions Made
- Shared ChatLink for room and dialog rows (K008: three uses of the unread suffix)
- Menu tests assert link names with a whitespace-tolerant regexp because the accessible-name library trims the sr-only span's leading space ("bob(AFK)"); text content keeps the space

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Known Stubs
None

## Threat Flags
None

## Next Phase Readiness
Sidebar entry points for contacts are done; remaining plans in the phase can build on the shared dialogs.

## Self-Check: PASSED
- Files modified exist; commits 2abbde9, 64cbddd, f815795, 0c3b5ee on branch
- Full frontend suite 487 passed, biome clean, build succeeded with labels in dist

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
