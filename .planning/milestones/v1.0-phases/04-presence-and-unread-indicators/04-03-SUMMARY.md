---
phase: 04-presence-and-unread-indicators
plan: 03
subsystem: api
tags: [fastapi, presence, websocket, policy]

requires:
  - phase: 04-presence-and-unread-indicators
    provides: PresenceTracker with published map and topics_of, UserPresence and PresenceChanged (plan 01)
provides:
  - policy.can_see_presence, the single topic-overlap predicate for who may see whose presence
  - PresenceService.snapshot and GET /api/v1/presence/ answering [{user_id, status}] for online and AFK co-members and the caller
  - Joiner's current status published to the room right after member.joined
affects: [04-05 SPA snapshot on socket open, 07 dialog presence audience]

actuals:
  tokens: 5000
  tasks: 2
  commits: 4
plan_head_before: 046a2990371d53cf7e4efd60b1aacc01e13586a8
plan_head_after: 906c7d5c2a6c20bacecfd3ee32c7f86cf1db78de

tech-stack:
  added: []
  patterns:
    - "Snapshot reads the tracker's published map so REST and presence.changed never disagree"
    - "Presence visibility compares topic sets, the same audience presence.changed reaches"

key-files:
  created:
    - backend/app/services/presence.py
    - backend/app/api/v1/endpoints/presence.py
    - backend/tests/test_api/test_presence.py
  modified:
    - backend/app/policy.py
    - backend/app/api/v1/api.py
    - backend/app/services/room.py
    - backend/tests/test_policy.py
    - backend/tests/test_api/test_room_membership.py

key-decisions:
  - "Member presence comes only from the snapshot and the event stream, never from the members response (K035: no second copy in the members cache; K032 'needs different permissions' exception)"
  - "Snapshot path is /api/v1/presence/ with trailing slash, a bare list bounded by connected users"
  - "AFK snapshot test drives one tab with idle_ms over the idle threshold, which is deterministic against the alice socket's presence.changed frame"

requirements-completed: [PRES-01, PRES-05]

coverage:
  - id: D1
    description: "GET /api/v1/presence/ lists online and AFK statuses of the caller and users sharing a chat, keeps a user inside the offline grace, and never lists a stranger"
    requirement: PRES-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_presence.py (5 tests: online, afk, stranger, grace, 401)"
        status: pass
      - kind: unit
        ref: "backend/tests/test_policy.py#test_presence_is_visible_when_the_topic_sets_overlap"
        status: pass
    human_judgment: false
  - id: D2
    description: "An online or AFK joiner's status reaches every room socket after member.joined; an offline joiner adds no frame"
    requirement: PRES-05
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_an_active_joiner_shows_online_to_the_room"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_room_membership.py#test_an_offline_joiner_adds_no_presence_frame"
        status: pass
    human_judgment: false

duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 04 Plan 03: Presence snapshot and joiner status Summary

**GET /api/v1/presence/ serves the tracker's published statuses filtered by a topic-overlap policy, and a room join pushes the joiner's live status to existing members.**

## Performance

- **Duration:** 3 min
- **Tasks:** 2
- **Files modified:** 8 (3 created)

## Accomplishments
- `policy.can_see_presence` is the one visibility predicate; `PresenceService.snapshot` applies it to `presence.published` against the caller's user and chat topics.
- `GET /api/v1/presence/` registered at prefix `/presence`; 401 without a cookie via `current_user`.
- `join_write_step` after-commit publishes `PresenceChanged` for the joiner when a status is published, so member panels never show the joiner offline.

## Task Commits

1. **Task 1: presence snapshot** - `888523a` (test, RED: 404 on the snapshot route), `393ef6f` (feat)
2. **Task 2: joiner status on join** - `be6d2dd` (test, RED: no presence.changed frame, TimeoutError), `906c7d5` (feat)

## Files Created/Modified
- `backend/app/policy.py` - can_see_presence
- `backend/app/services/presence.py` - PresenceService.snapshot and presence_service
- `backend/app/api/v1/endpoints/presence.py` - route-thin GET handler
- `backend/app/api/v1/api.py` - router registration
- `backend/app/services/room.py` - joiner PresenceChanged publish
- `backend/tests/test_policy.py`, `backend/tests/test_api/test_presence.py`, `backend/tests/test_api/test_room_membership.py` - coverage

## Decisions Made
See key-decisions; all follow the plan's recorded decisions.

## Deviations from Plan

None - plan executed exactly as written. The AFK test uses a single tab sending an over-threshold idle_ms instead of the two-socket sequence, which tests the same snapshot behaviour without a timing race.

## Issues Encountered
None

## Verification
- `uv run pytest -q`: 382 passed; ruff check, ruff format and mypy clean.

## Next Phase Readiness
Plan 05 can call the snapshot on socket open and refetch it on its own member.joined.

## Self-Check: PASSED
- Created files exist; commits 888523a, 393ef6f, be6d2dd, 906c7d5 are ancestors of HEAD.
