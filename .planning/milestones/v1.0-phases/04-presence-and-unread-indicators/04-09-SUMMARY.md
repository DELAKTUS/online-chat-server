---
phase: 04-presence-and-unread-indicators
plan: 09
subsystem: ui
tags: [react, radix-accordion, tanstack-query, unread, document-title]
requires:
  - phase: 04-presence-and-unread-indicators
    provides: formatCount and the live unread_count in the chat-list cache (plan 07)
provides:
  - RoomLink in Sidebar showing "(N)" or "(99+)" after the room name
  - Collapsed sidebar groups listing rooms with unread messages outside Radix content
  - AppLayout document.title effect with the capped unread total
affects: []
actuals:
  tokens: 2131
  tasks: 2
  commits: 4
plan_head_before: b630f1ecc3866d127fcdf85009d3e24c58e6dc20
plan_head_after: ef37a896274d2666f9d5b84853f5d7871bbc6022
tech-stack:
  added: []
  patterns:
    - "Closed Radix Accordion content unmounts, so collapsed groups render their unread rooms as siblings of Accordion.Content"
    - "Tab title is one effect on the summed count; cleanup resets to Chat"
key-files:
  created:
    - frontend/src/components/AppLayout.test.tsx
  modified:
    - frontend/src/components/Sidebar.tsx
    - frontend/src/components/Sidebar.test.tsx
    - frontend/src/components/AppLayout.tsx
key-decisions:
  - "Collapsed groups render unread rooms outside Accordion.Content because Radix unmounts closed content"
  - "document.title is set by an effect, not a rendered title element, because index.html already has one"
requirements-completed: [NOTF-01, NOTF-04]
coverage:
  - id: D1
    description: "A room with unread messages shows (N) after its name, (99+) from 100, no parentheses at zero"
    requirement: NOTF-01
    verification:
      - kind: unit
        ref: "frontend/src/components/Sidebar.test.tsx#shows the unread count in parentheses after the room name"
        status: pass
    human_judgment: false
  - id: D2
    description: "A collapsed group lists only rooms with unread messages, each with its count; opening it lists every room once"
    requirement: NOTF-01
    verification:
      - kind: unit
        ref: "frontend/src/components/Sidebar.test.tsx#lists rooms with unread messages in a collapsed group and hides the rest"
        status: pass
    human_judgment: false
  - id: D3
    description: "The tab title is (N) Chat with the capped sum of per-chat counts, Chat at zero, following removals and resetting on unmount"
    requirement: NOTF-04
    verification:
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#shows the unread total of all chats"
        status: pass
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#caps the total at 99+ from 100"
        status: pass
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#follows count changes and removed chats"
        status: pass
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#resets the title when the layout unmounts"
        status: pass
    human_judgment: false
  - id: D4
    description: "Two tabs of one user show the same sidebar count and title live, clearing together on open and after leaving (SC4)"
    requirement: NOTF-04
    verification: []
    human_judgment: true
    rationale: "Cross-tab behaviour with real sockets on the compose stack; the plan's human-check, not run by the executor"
duration: 2min
completed: 2026-11-28
status: complete
---

# Phase 04 Plan 09: Unread Counts in Sidebar and Tab Title Summary

**Sidebar rooms show "(N)"/"(99+)" after their names, collapsed groups keep unread rooms visible, and the tab title shows the capped unread total via one document.title effect in AppLayout.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-28T14:13:10Z
- **Completed:** 2026-11-28T14:15:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- `RoomLink` renders the existing NavLink plus ` (${formatCount(unread_count)})` when the count is above zero
- Collapsed groups list rooms with unread messages next to Accordion.Content; open groups still list every room once
- `AppLayout` sums `unread_count` from the cached chat list and sets `document.title` to `(N) Chat`, `(99+) Chat` or `Chat`; cleanup resets it

## Task Commits

1. **Task 1: Unread counts after room names, also in collapsed groups** - `386a53b` (test), `ff34bc2` (feat)
2. **Task 2: The tab title shows the unread total** - `a18ce85` (test), `ef37a89` (feat)

**Plan metadata:** docs commit (complete plan)

## Files Created/Modified
- `frontend/src/components/Sidebar.tsx` - RoomLink and the collapsed-group unread list
- `frontend/src/components/Sidebar.test.tsx` - fixtures carry last_read_seq and unread_count; two new tests
- `frontend/src/components/AppLayout.tsx` - unread total and the title effect
- `frontend/src/components/AppLayout.test.tsx` - five title tests

## TDD Gate Compliance

RED commits `386a53b` and `a18ce85` failed on the planned assertions (missing "(N)" link names, title not "(N) Chat"); GREEN commits `ff34bc2` and `ef37a89` follow them. No refactor commits.

## Decisions Made
- Collapsed groups render their unread rooms outside Accordion.Content because Radix unmounts closed content.
- No unread total on collapsed group headers (per the plan's deferred ideas).

## Deviations from Plan

None - plan executed as written. One acceptance criterion is a line-count proxy that the natural fixture does not reach: `grep -c 'unread_count' Sidebar.test.tsx` prints 1, not the expected 3+, because the fixture takes an `unreadCount` parameter and writes the field once. Every behaviour the criterion stands for passes and padding the file to hit the count was rejected.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Human Check Pending
The plan's cross-tab check on the compose stack (two tabs, 3 messages, open in tab 1, then leave) was not run by the executor. Expected: both tabs show "general (3)" and "(3) Chat", clear together on open, and the title stays "Chat" after leaving.

## Next Phase Readiness
Last plan of the phase: counts and title are wired end to end, ready for phase verification and the human check.

## Self-Check: PASSED
