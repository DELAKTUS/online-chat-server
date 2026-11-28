---
phase: 04-presence-and-unread-indicators
plan: 01
subsystem: realtime
tags: [presence, websocket, fastapi, asyncio]

requires:
  - phase: 02-realtime-room-chat
    provides: Hub, Connection, /ws handshake with chat and user topics
provides:
  - PresenceTracker combining per-tab activity into one status per user, published only on change
  - Activity client frame and presence.changed server event
  - Hub.publish_union (one frame per socket across several topics)
  - presence-sweep lifespan task
affects: [04-03 presence snapshot, 04-05 SPA presence hook]

actuals:
  tokens: 6700
  tasks: 2
  commits: 2
plan_head_before: 992876e9f1366a280911062681f35364695a4d14
plan_head_after: 5bd5af2f1ed91e01331ed5cfdf3ac01e8d5bf266

tech-stack:
  added: []
  patterns:
    - "Per-tab state, derived per-user status, last published value kept only for change detection"
    - "Per-user call_later grace timer for offline; sweep only handles idle tabs"

key-files:
  created:
    - backend/app/realtime/presence.py
    - backend/app/schemas/presence.py
    - backend/tests/test_realtime/test_activity.py
    - backend/tests/test_realtime/test_presence.py
    - backend/tests/test_core/test_lifespan.py
  modified:
    - backend/app/core/config.py
    - backend/app/core/lifespan.py
    - backend/app/realtime/hub.py
    - backend/app/realtime/ws.py
    - backend/app/schemas/events.py
    - backend/tests/conftest.py
    - backend/tests/test_openapi.py

key-decisions:
  - "Presence lives only in process memory; no DB or session-row writes"
  - "presence.changed is non-droppable: a full queue closes the socket with 1013 and the reconnect snapshot restores state"
  - "Offline is published only by the grace timer, never by the sweep, so an unreported reload tab cannot flap the user"

requirements-completed: [PRES-02, PRES-03, PRES-04, PRES-05]

coverage:
  - id: D1
    description: "An activity frame makes the user online and every co-member socket plus the user's other tabs get one presence.changed; users sharing no chat get none"
    requirement: PRES-02
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_activity.py#test_activity_reaches_the_co_member_and_every_tab_of_the_sender_once"
        status: pass
      - kind: integration
        ref: "backend/tests/test_realtime/test_activity.py#test_a_user_sharing_no_chat_receives_nothing"
        status: pass
    human_judgment: false
  - id: D2
    description: "AFK only after more than 60 s idle across all tabs, published at the first sweep after; idle_ms clamped; first-activity rule at 5 s"
    requirement: PRES-03
    verification:
      - kind: unit
        ref: "backend/tests/test_realtime/test_presence.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "Offline published only after the last socket closes plus the 1 s grace; a reload inside the grace publishes nothing"
    requirement: PRES-04
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_activity.py#test_a_reload_inside_the_grace_publishes_nothing"
        status: pass
    human_judgment: false
  - id: D4
    description: "presence-sweep lifespan task runs, logs a crash and stops on shutdown"
    requirement: PRES-05
    verification:
      - kind: integration
        ref: "backend/tests/test_core/test_lifespan.py"
        status: pass
    human_judgment: false

duration: 5min
completed: 2026-11-28
status: complete
---

# Phase 4 Plan 01: Presence Tracker Summary

**Server-side presence: per-tab activity frames combined per user into online/afk/offline, published as presence.changed to every co-member socket only on change, with a 1 s offline grace timer and a one-second idle sweep run as a named lifespan task.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-28T13:42:36Z
- **Completed:** 2026-11-28T13:47:00Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments
- Tracer: activity frame to /ws to PresenceTracker to Hub.publish_union to every co-member queue as one presence.changed.
- Idle logic: AFK at the first sweep after 60 s of idleness in every tab, idle_ms clamped to 0..61000, unreported tabs counted idle after 5 s.
- Offline via a per-user grace timer cancelled by a new tab of the same user.
- Tracer verified end-to-end (task verify re-run: tests, ruff, mypy green) before expansion; full backend suite 351 passed.

## Task Commits

1. **Task 1: Tracer, activity frame to presence.changed** - `69db6db` (feat)
2. **Task 2: Sweep, clamp, first-activity rule, lifespan task** - `5bd5af2` (feat)

**Plan metadata:** recorded in the docs(04-01) commit.

## Files Created/Modified
- `backend/app/realtime/presence.py` - TabState, PresenceTracker, singleton
- `backend/app/schemas/presence.py` - PresenceStatus, UserPresence
- `backend/app/schemas/events.py` - PresenceChanged, Activity, ClientMessage union
- `backend/app/realtime/hub.py` - publish_union, shared _deliver
- `backend/app/realtime/ws.py` - opened/activity/closed wiring
- `backend/app/core/config.py` - four PRESENCE_* settings
- `backend/app/core/lifespan.py` - presence-sweep task
- tests: test_activity, test_presence, test_lifespan, conftest reset, openapi unions

## Decisions Made
- Followed the plan; the tracker holds no per-user online flag, only per-tab records.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Lifespan shutdown awaits the sweep with gather(return_exceptions=True)**
- **Found during:** Task 2
- **Issue:** awaiting the cancelled task inside suppress(CancelledError) re-raises when the sweep had already crashed, breaking shutdown after the crash was logged.
- **Fix:** `await asyncio.gather(sweep, return_exceptions=True)` after cancel.
- **Files modified:** backend/app/core/lifespan.py
- **Committed in:** 5bd5af2

**2. [Rule 2 - Missing Critical] opened() also drops the stale last_topics entry**
- **Found during:** Task 1
- **Issue:** a reconnect inside the grace left last_topics stale.
- **Files modified:** backend/app/realtime/presence.py
- **Committed in:** 69db6db

Added a crash-logging test in test_lifespan.py beyond the plan list.

---

**Total deviations:** 2 auto-fixed (1 bug, 1 missing critical). **Impact:** none on scope.

## Issues Encountered
- Fake-clock tests initially tracked the observer connection, which the sweep turned AFK; the observer is now untracked.
- Mutation checks (K020): flipping `<=` to `<`, dropping the clamp, firing offline immediately, and removing the first-activity threshold each fail a test. Removing only `handle.cancel()` in opened() is not detectable because _settle_offline also returns when the user has tabs; removing both is caught by the reload test.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Plan 03 can read `presence.published` and `presence.topics_of(user_id)`; plan 05 consumes presence.changed and sends activity frames.

## Self-Check: PASSED
