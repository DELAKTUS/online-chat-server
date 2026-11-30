---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 09
subsystem: realtime
tags: [presence, websocket, friendship, user-ban, fastapi]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: announce_friendship_ended, accept_write_step, messaging_allowed_clause, partner lateral
provides:
  - PresenceTracker.hidden, the per-user set of dialog topics excluded from that user's presence publishes
  - policy.frozen_dialog_ids and ChatMemberRepository.frozen_dialog_ids
  - presence snapshot that lists friends and drops former friends unless a room is shared
affects: [phase 07 verification, frontend presence indicators]

actuals:
  tokens: 4500
  tasks: 2
  commits: 2
plan_head_before: 3ec5dc00683d577013ec09ce6eb8edfeb1f7a186
plan_head_after: 0215ffbd67ee56b0c0356f6008e4a8be2e2b0728

tech-stack:
  added: []
  patterns:
    - "In-memory hidden-topic set rebuilt at each handshake and updated after commit, repeated under hub.user_locks so a racing handshake cannot undo it"

key-files:
  created: []
  modified:
    - backend/app/realtime/presence.py
    - backend/app/realtime/ws.py
    - backend/app/policy.py
    - backend/app/repositories/chat_member.py
    - backend/app/services/friendship.py
    - backend/app/services/friend_request.py
    - backend/app/services/user_ban.py
    - backend/app/services/presence.py
    - backend/tests/conftest.py
    - backend/tests/test_api/test_presence.py
    - backend/tests/test_policy.py
    - backend/tests/test_api/test_room_membership.py
    - backend/tests/test_api/test_friend_requests.py

key-decisions:
  - "Presence exclusion is an in-memory set per user (D-31): the tracker publishes synchronously from timers with no database session; the tables stay the source of truth and the snapshot reads them on every request"
  - "announce_friendship_ended is async and owns the hide step for both remove friend and ban"

requirements-completed: [PRES-01, FRND-01]

coverage:
  - id: D1
    description: "Friends see each other's status live through their dialog"
    requirement: PRES-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_presence.py#test_friends_with_no_shared_room_hear_each_others_status"
        status: pass
    human_judgment: false
  - id: D2
    description: "After removal or a ban in either direction no status crosses the dialog; a shared room still carries it once; re-friending restores it"
    requirement: PRES-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_presence.py#test_after_the_friendship_ends_no_status_change_crosses_the_dialog"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_presence.py#test_friending_again_restores_presence_through_the_dialog"
        status: pass
    human_judgment: false
  - id: D3
    description: "Hide and unhide survive a handshake that read the database before the commit"
    requirement: FRND-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_presence.py#test_a_handshake_that_read_before_a_removal_cannot_undo_the_hide"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_presence.py#test_a_handshake_that_read_before_an_accept_cannot_undo_the_unhide"
        status: pass
    human_judgment: false
  - id: D4
    description: "The snapshot lists friends and drops former friends unless a room is shared"
    requirement: PRES-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_presence.py#test_snapshot_drops_a_former_friend_unless_they_share_a_room"
        status: pass
    human_judgment: false

duration: 7min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 09: Presence Through Frozen Dialogs Summary

**Per-user hidden dialog topics keep presence off a dialog once the friendship ends or a ban stands, live and in the snapshot, with handshake-race-safe updates under hub.user_locks**

## Performance

- **Duration:** 7 min
- **Started:** 2026-11-29T00:28:00Z
- **Completed:** 2026-11-29T00:35:00Z
- **Tasks:** 2
- **Files modified:** 13

## Accomplishments
- `PresenceTracker.hidden` filters each user's own publish topics; each handshake rebuilds it from `policy.frozen_dialog_ids`.
- `announce_friendship_ended` (now async, awaited by remove and ban) and `accept_write_step`'s after-commit work update both users' sets at once and again under each user's lock.
- The snapshot subtracts the viewer's frozen dialogs from the viewer topics, reading the database on every request.

## Task Commits

1. **Task 1: Presence stops flowing through a frozen dialog and resumes on re-friending** - `f6e2543` (feat)
2. **Task 2: The presence snapshot lists friends and drops former friends** - `0215ffb` (feat)

## Files Created/Modified
- `backend/app/realtime/presence.py` - `hidden` set used by `_publish`
- `backend/app/realtime/ws.py` - handshake sets `presence.hidden` from the database
- `backend/app/policy.py`, `backend/app/repositories/chat_member.py` - `frozen_dialog_ids`
- `backend/app/services/friendship.py`, `friend_request.py`, `user_ban.py` - hide on end, unhide on accept
- `backend/app/services/presence.py` - snapshot filter
- `backend/tests/` - presence, policy, conftest reset; `send_activity` moved to `test_room_membership.py`

## Decisions Made
- In-memory hidden set per user, as recorded in the plan (D-31, K035).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Circular test import**
- **Found during:** Task 1
- **Issue:** `test_friend_requests` imported `send_activity` from `test_presence`, so `test_presence` could not import `befriend` and `send_request` from `test_friend_requests`.
- **Fix:** moved `send_activity` to `tests/test_api/test_room_membership.py`, imported by both.
- **Files modified:** backend/tests/test_api/test_room_membership.py, test_friend_requests.py, test_presence.py
- **Committed in:** f6e2543

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** test-only move, no behavior change.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
Presence follows the friendship state; plan 07-10 can proceed.

## Self-Check: PASSED

Full suite 821 passed, ruff and mypy clean. Mutations that ignore `hidden`, drop the snapshot filter, drop either lock step, or publish before hiding each fail a named test.

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
