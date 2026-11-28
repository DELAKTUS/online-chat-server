---
phase: 04-presence-and-unread-indicators
plan: 06
subsystem: ui
tags: [presence, activity, throttle, react, zustand, vitest]

requires:
  - phase: 04-presence-and-unread-indicators
    provides: activity.ts sender seam, presence store and PresenceMarker (plan 05)
provides:
  - interaction listeners in activity.ts with a 5 s leading-and-trailing throttle and idle_ms measured at send time
  - right panel with Owner marker, Admins and Members rows marked and ordered online, AFK, offline, then name, then user id
affects: [04-07, 04-08, 04-09, phase-06 manage-room members tab]

actuals:
  tokens: 3389
  tasks: 2
  commits: 4
plan_head_before: 0f46331080b1b3e2828efd260137bfbab22d7fc5
plan_head_after: 3bf1e9d03a72fe6aca282ef475696ea3f3e6d92d

tech-stack:
  added: []
  patterns:
    - "Throttle by timestamp: one lastSent and one trailing timer; handler stores numbers only, so pointermove causes no render"
    - "Panel subscribes to the whole presence map and re-sorts in one useMemo"

key-files:
  created:
    - frontend/src/ws/activity.test.ts
  modified:
    - frontend/src/ws/activity.ts
    - frontend/src/components/RightPanel.tsx
    - frontend/src/components/RightPanel.test.tsx

key-decisions:
  - "MemberRow wrapper dropped: after the status prop change it only forwarded to PresenceMarker, so the three call sites use PresenceMarker directly"
  - "Panel subscribes to the whole presence map; every change re-sorts (D-13); Phase 8 measures 1,000 rows"
  - "Equal status and name fall back to user id so row order is stable"

requirements-completed: [PRES-01, PRES-02, PRES-03, PRES-04, UI-04]

duration: 3min
completed: 2026-11-28
status: complete

coverage:
  - id: D1
    description: "Interaction listeners and the 5 s leading-and-trailing activity throttle with true idle_ms"
    requirement: PRES-02
    verification:
      - kind: unit
        ref: "frontend/src/ws/activity.test.ts"
        status: pass
    human_judgment: false
  - id: D2
    description: "Right panel shows visibility, owner, admins and members each marked, ordered by status then name, re-sorted live, actions below Members"
    requirement: UI-04
    verification:
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx"
        status: pass
    human_judgment: false
  - id: D3
    description: "Two tabs of one user show online while either is used, AFK after more than 1 minute idle in both, offline after both close, each within 2 s; dead network offline after 21 to 41 s"
    requirement: PRES-03
    verification: []
    human_judgment: true
    rationale: "Real browser timers, tab visibility and network loss cannot be reproduced in jsdom; the timings are judged against a stopwatch on the compose stack (SC2, SC3)"
---

# Phase 04 Plan 06: Activity throttle and status-ordered right panel Summary

**Browser interaction reports throttled to one frame per 5 s per tab with accurate idle time, and a right panel that marks owner, admins and members and re-sorts them by status the moment presence changes**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T14:03:50Z
- **Completed:** 2026-11-28T14:06:30Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- keydown, pointerdown, pointermove, wheel, focus and a tab becoming visible count as interaction; scroll and a tab becoming hidden do not
- First interaction after a quiet 5 s window sends at once; a busy window sends one trailing frame with idle_ms computed at send time; stopActivity clears listeners and the pending timer
- Right panel order: Room info, visibility, Owner with marker, Admins, Members (N), then the leave button or owner notice
- Admins and Members sorted online, AFK, offline (unknown counts as offline), then username case-insensitive, then user id

## Task Commits

1. **Task 1: Interaction listeners and the 5 s throttle** - `be47888` (test, RED), `31445ee` (feat, GREEN)
2. **Task 2: Right panel with Owner, Admins and Members marked and ordered** - `40f36ef` (test, RED), `3bf1e9d` (feat, GREEN)

**Plan metadata:** docs commit (complete plan)

## Files Created/Modified
- `frontend/src/ws/activity.ts` - listeners, THROTTLE_MS, leading and trailing send
- `frontend/src/ws/activity.test.ts` - fake-timer throttle and listener tests
- `frontend/src/components/RightPanel.tsx` - status-then-name comparator, markers, action buttons moved below Members
- `frontend/src/components/RightPanel.test.tsx` - new order, marker text, live re-sort, stable order, action placement

## Decisions Made
See key-decisions. D-14 (Manage room Members tab order) stays with Phase 6.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Minimal diff] Removed single-use MemberRow wrapper**
- **Found during:** Task 2
- **Issue:** Plan kept MemberRow with a status prop; it then only forwarded props to PresenceMarker, a trivial wrapper the repo rules (K008) forbid
- **Fix:** Rows render PresenceMarker directly with a local statusOf helper
- **Files modified:** frontend/src/components/RightPanel.tsx
- **Committed in:** 3bf1e9d

---

**Total deviations:** 1 (rule-driven simplification). **Impact:** none on behaviour.

## Issues Encountered
None

## Human Checks Pending
- Task 1 human check (SC2, SC3): two tabs of one user on the compose stack, stopwatch timings, reload without offline flicker, network off shows offline after 21 to 41 s
- Task 2 human check (SC1): panel layout and live re-sort in a real browser

Not run by the executor: needs the compose stack, real browsers and a stopwatch. The automated verify (vitest, biome, build, built-asset label loop) passed.

## Known Stubs
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Presence is complete in the browser; plans 07 to 09 continue with unread indicators.

## Self-Check: PASSED
- Files exist: activity.ts, activity.test.ts, RightPanel.tsx, RightPanel.test.tsx
- Commits be47888, 31445ee, 40f36ef, 3bf1e9d reachable from HEAD
- npm test (239 tests), lint and build exit 0

---
*Phase: 04-presence-and-unread-indicators*
*Completed: 2026-11-28*
