---
phase: 04-presence-and-unread-indicators
plan: 05
subsystem: ui
tags: [websocket, presence, zustand, react, openapi-typescript]

requires:
  - phase: 04-presence-and-unread-indicators
    provides: activity client frame and presence.changed event (plans 01 and 03), GET /api/v1/presence/ snapshot (plan 03)
provides:
  - SPA sends an activity frame first on every socket open (idle_ms 0 for a visible page, 61000 for a page loaded hidden)
  - zustand presence map fed by presence.changed and by the REST snapshot with buffered replay
  - PresenceMarker rows on the room member lists (glyph, name, status word, sr-only online)
  - regenerated schema.d.ts with presence, read_state and unread_count types
affects: [04-06 interaction listeners and right panel, 04-07 unread badges, 04-08, 04-09]

actuals:
  tokens: 7236
  tasks: 2
  commits: 3
plan_head_before: 29a75b9289800698dc862c8040800ba6dc83d831
plan_head_after: c10e9cea8f79e7a84e89ea4f8146a1b4d072dcff

tech-stack:
  added: []
  patterns:
    - "Buffered snapshot replay: apply() pushes into every in-flight refresh buffer, refreshPresence overlays the buffer on the snapshot so the newest status wins"
    - "activity.ts takes its sender as an argument instead of importing socket.ts, so there is no import cycle"

key-files:
  created:
    - frontend/src/ws/activity.ts
    - frontend/src/state/presenceStore.ts
    - frontend/src/state/presenceStore.test.ts
    - frontend/src/components/PresenceMarker.tsx
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/ws/socket.ts
    - frontend/src/ws/events.ts
    - frontend/src/components/RightPanel.tsx
    - frontend/src/components/CreateRoomDialog.tsx
    - frontend/src/components/RightPanel.test.tsx
    - frontend/src/ws/socket.test.ts
    - frontend/src/ws/events.test.ts

key-decisions:
  - "Presence lives in one zustand map; unread counts stay in the TanStack chat-list cache"
  - "The snapshot replaces the whole map, so a user who went offline while this tab was disconnected loses the stale marker"
  - "A failed snapshot request or a dropped socket never clears the map; there is no unknown marker"

requirements-completed: [PRES-01, PRES-02, PRES-05, UI-04]

duration: 4 min
completed: 2026-11-28
status: complete

coverage:
  - id: D1
    description: "Socket open sends an activity frame first, idle_ms capped at 61000 and 61000 for a page loaded hidden"
    requirement: PRES-02
    verification:
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts#activity report"
        status: pass
    human_judgment: false
  - id: D2
    description: "presence.changed repaints member rows with the marker text; members without a status read offline; screen readers get the status word"
    requirement: PRES-01
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#reports activity on open and repaints member rows from presence.changed"
        status: pass
    human_judgment: false
  - id: D3
    description: "Presence snapshot on every socket open and on own member.joined, with buffered replay so events racing the request are never lost; failures keep the markers"
    requirement: PRES-01
    verification:
      - kind: unit
        ref: "frontend/src/state/presenceStore.test.ts#refreshPresence"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/socket.test.ts#presence snapshot"
        status: pass
      - kind: unit
        ref: "frontend/src/ws/events.test.ts#reloads the presence snapshot when the current user joins, not for others"
        status: pass
    human_judgment: false
  - id: D4
    description: "A room created in this tab enters the chat-list cache with last_read_seq 0 and unread_count 0; regenerated types compile"
    requirement: UI-04
    verification:
      - kind: other
        ref: "npm --prefix frontend run build (tsc --noEmit && vite build)"
        status: pass
    human_judgment: false
---

# Phase 4 Plan 05: SPA presence wiring Summary

**Activity report on every socket open, a zustand presence map fed by presence.changed and a buffered-replay REST snapshot, and glyph-plus-word markers on the room member rows**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T13:59:47Z
- **Completed:** 2026-11-28T14:03:30Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- First frame on every open is `{type: activity, activity: {idle_ms}}`, capped at 61000, 61000 for a page loaded hidden
- Member rows show "● alice", "◐ carol (AFK)", "○ mike (offline)"; the glyph is aria-hidden and online is read through an sr-only word
- Snapshot reload on every open and on the tab's own member.joined; events that arrive during the request are replayed over the snapshot
- Regenerated schema.d.ts; CreateRoomDialog supplies last_read_seq 0 and unread_count 0 for a new room

## Task Commits

1. **Task 1: Tracer part 2: activity on open, presence.changed into the store, markers on member rows** - `62fa371` (feat)
2. **Task 2: Presence snapshot with buffered replay** - `a2cd8ad` (test, RED), `c10e9ce` (feat, GREEN)

**Plan metadata:** committed with this summary (docs)

## Files Created/Modified
- `frontend/src/ws/activity.ts` - startActivity, reportActivity, stopActivity
- `frontend/src/state/presenceStore.ts` - usePresenceStore (byUser, apply, replace) and refreshPresence
- `frontend/src/components/PresenceMarker.tsx` - glyph, name and status word
- `frontend/src/ws/socket.ts` - sendFrame, activity report and snapshot on open
- `frontend/src/ws/events.ts` - presence.changed case, snapshot reload on own join
- `frontend/src/components/RightPanel.tsx` - MemberRow renders PresenceMarker
- `frontend/src/components/CreateRoomDialog.tsx` - new room starts with cursor 0 and no unread

## Decisions Made
- activity.ts takes the sender as an argument so it does not import socket.ts
- The tracer's tests read member rows through Virtuoso's `[data-index]` items, because the marker holds nested spans that a text query matches twice

## Deviations from Plan

None - plan executed exactly as written.

## TDD Gate Compliance

Task 2 followed RED then GREEN: `a2cd8ad` added the tests (the presenceStore tests failed with "refreshPresence is not a function" because the export did not exist yet; the socket and events tests failed on their request-count assertions), `c10e9ce` made them pass.

## Issues Encountered

None

## Known Stubs

None

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Plan 06 adds the interaction listeners and 5 s throttle to activity.ts and finishes the right panel ordering
- Contact-list markers ship with FRND-01 in Phase 7

---
*Phase: 04-presence-and-unread-indicators*
*Completed: 2026-11-28*

## Self-Check: PASSED
