---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 15
subsystem: testing
tags: [explain-analyze, postgres, websocket, nginx, smoke, k029]

requires:
  - phase: 07-friends-user-bans-and-personal-dialogs
    provides: friend, ban and dialog reads (plans 02 to 07), member menu (plan 14), compose stack with nginx
provides:
  - Demo-sized seed of 50 dialogs per ring user and for the probe, with friendships, bans and pending requests, in scripts/explain_plans.py
  - EXPLAIN ANALYZE gate over the chat list with dialog rows, frozen dialogs, partner, messaging gate, pair lookups, request and ban lists, invitation delete
  - Friend request, accept, dialog message and ban smoke through nginx in scripts/ws_smoke.py
affects: [phase-07-verification]

actuals:
  tokens: 2594
  tasks: 2
  commits: 2
plan_head_before: cc737023ffcb39b0864c154f1aba57b707958a4b
plan_head_after: 4cee816ed95ac076dc96a11add978872365f8148

tech-stack:
  added: []
  patterns:
    - "Dialog seed built from one unnest of chat, low, high, kind and flip arrays shared by five INSERT statements"
    - "Merge join inputs are exempt from the too-few-rows half of the 10x estimate check"

key-files:
  created: []
  modified:
    - scripts/explain_plans.py
    - scripts/ws_smoke.py

key-decisions:
  - "A Merge Join input that reads fewer rows than estimated is not flagged: the join stops reading once the other side is exhausted"

requirements-completed: [FRND-01, FRND-02, FRND-04, FRND-06, FRND-07, FRND-09, NOTF-02, MSG-02]

coverage:
  - id: D1
    description: "Query plans of every new Phase 7 read pass the K029 gate on demo-sized dialog data and the run leaves the compose database unchanged"
    requirement: "FRND-01"
    verification:
      - kind: integration
        ref: "scripts/explain_plans.py via docker compose exec backend python -I -c (EXPLAIN OK, before and after counts equal)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Friend request, accept, dialog message and ban reach the other side's open socket through nginx within 3 s; the banned user's post answers 403 read-only"
    requirement: "FRND-02"
    verification:
      - kind: integration
        ref: "scripts/ws_smoke.py via docker compose exec backend python -I - (WS SMOKE OK)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Two-browser click-through of the five Phase 7 success criteria (Contacts, presence glyphs, dialog screen, member menu, ban and read-only layout)"
    verification: []
    human_judgment: true
    rationale: "Real browsers, live sockets, presence timing and layout; the tests use jsdom and the ASGI transport. Deferred to the end-of-phase verifier."

duration: 7min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 15: Phase-level evidence on the compose stack Summary

**EXPLAIN ANALYZE gate on 7,550 seeded dialogs for every Phase 7 read plus a request, accept, dialog message and ban smoke through nginx on open sockets, both green.**

## Performance

- **Duration:** 7 min
- **Started:** 2026-11-29T00:56:50Z
- **Completed:** 2026-11-29T01:04:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Seeded 300 ring users with exactly 50 dialogs each (25 forward, 25 backward) and a probe with 50 dialogs (40 friends, 10 frozen: 2 bans, 4 requests, 4 none); ring pairs are 80% friends, 5% bans, 10% requests; one more probe ban covers the invitation delete.
- Added nine labels: frozen dialogs, dialog partner, messaging allowed, friendship, ban either way, pending request, friend requests, user bans, invitations from a banned user. The chat list label now covers dialog rows. Both workloads: 35 statements each, no FAIL, EXPLAIN OK, dead tuples 0, before and after table counts equal.
- Smoke through http://web: request reached B in 0.016 s, accept reached A as friendship.created in 0.009 s, dialog message 0.026 s, ban reached B as friendship.deleted in 0.010 s, no user_ban.created on B's socket, B's post answered 403 "This conversation is read-only".
- Phase-level suites green: backend pytest 821 passed, ruff and mypy app clean; frontend vitest 510 passed, biome and build clean.

## Task Commits

1. **Task 1: Query plans of the Phase 7 reads on demo-sized data** - `12a698c` (test)
2. **Task 2: Friends smoke through nginx and the two-browser click-through** - `4cee816` (test)

**Plan metadata:** docs commit following this file.

## Files Created/Modified

- `scripts/explain_plans.py` - dialog seed, nine new labels, four tables in TOUCHED, merge join check
- `scripts/ws_smoke.py` - friends, dialog and ban block at the end of main()

## Decisions Made

- The join-input estimate check ignores a Merge Join input that reads fewer rows than estimated; too many rows still fails. See deviation 1.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Plan check flagged a correct merge join in the pre-existing "pending invitations of a user" label**
- **Found during:** Task 1
- **Issue:** The first full run failed on that Phase 6 label: under Nested Loop/Merge Join the rooms and users index scans read 151 and 29 rows against estimates of 2010 and 5027. The run of the unchanged HEAD script fails identically, so this is not caused by the new seed. A merge join stops reading an input once the other side is exhausted, so the lower actual count is not a misestimate; the plan reads 40 invitations and a few index rows. The Phase 6 run passed before the phase-5 harness (VACUUM FULL, default costs) was merged, which changed the join choice from nested loop to merge join. No repository, model or migration file was involved, so this fell under "the script itself".
- **Fix:** `violations` flags the too-many-rows side of the 10x check for every join and the too-few-rows side for every join except Merge Join.
- **Files modified:** scripts/explain_plans.py
- **Verification:** the full run then exits 0 with EXPLAIN OK in both workloads; the new labels were never flagged.
- **Committed in:** 12a698c

---

**Total deviations:** 1 auto-fixed (1 bug in the check)
**Impact on plan:** The gate stays strict for nested loops and hash joins and for under-estimates everywhere; no query or index change.

## Issues Encountered

- `mypy scripts/ws_smoke.py` reports three errors on the existing room-ban block (a reused `refused` name). They predate this plan; `mypy app` is clean and the script runs.
- Observation, not a failure: "frozen dialogs of a member" and the chat-list plan hash all of `friendships` (Seq Scan, 6,040 rows) for the can_post check, because `friendships` is not in LARGE_TABLES. Cost is milliseconds at demo size; it grows with the total number of friendships, not with the probe's 50 dialogs. A later gap-closure plan could correlate the check per dialog (it would touch chat_member.py and friendship.py, outside this plan's files).

## Known Stubs

None.

## Threat Flags

None. The plan adds no endpoint, auth path or schema change.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- The two-browser click-through (human-check of Task 2) is not run here; the end-of-phase verifier harvests it into UAT.
- The compose stack is rebuilt and healthy; the smoke left its wsa/wsb users in the compose database as in earlier runs.

## Self-Check: PASSED

- FOUND: scripts/explain_plans.py, scripts/ws_smoke.py
- FOUND commits: 12a698c, 4cee816
- Acceptance greps: frozen_dialog_ids 1, "dm_pairs" 1, friend_request.created 2, read-only text 1

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
