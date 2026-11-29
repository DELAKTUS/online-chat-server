---
phase: 09-jabber-client-access
plan: 10
subsystem: docs
tags: [readme, jabber, xmpp, phase-gate, capacity]
requires:
  - phase: 09-jabber-client-access
    provides: "5222 published as XMPP_PORT, xmpp-smoke service, friend-list rosters, public rooms as MUCs, XMPP_API_ENABLED switch (plans 02, 03, 05, 07)"
provides:
  - "README Ports row for 5222 (XMPP_PORT)"
  - "README ## Jabber section: four client settings, Gajim and Profanity examples, hosts-line fallback, rooms, contacts, demo logins, health and smoke commands"
  - "Six Jabber lines under Interpretations and known limits"
  - "Capacity check run command with -e XMPP_API_ENABLED=false"
  - "Phase gate recorded: 989 backend tests, healthy ejabberd, XMPP SMOKE OK, CAPACITY PASS on one tree"
affects: []
actuals:
  tokens: 1122
  tasks: 2
  commits: 1
plan_head_before: 1a71b11170d7f635d5528bffa7435c6a92dfd190
plan_head_after: 77d769d
tech-stack:
  added: []
  patterns: []
key-files:
  created: []
  modified:
    - README.md
key-decisions:
  - "The XMPP-03 line cites 'reading of XMPP-03' instead of a source-document section number, because no Jabber section number was verified"
requirements-completed: [XMPP-01, XMPP-02, XMPP-03, XMPP-04, XMPP-10]
coverage:
  - id: D1
    description: "README Ports row, Jabber section and six Jabber known-limit lines, in the Phase 8 section order"
    requirement: "XMPP-01"
    verification:
      - kind: other
        ref: "Task 1 label check (awk per-section grep), exit 0 with LABELS_OK; run on a copy without Gajim it prints 'missing label in ## jabber: Gajim'"
        status: pass
    human_judgment: false
  - id: D2
    description: "Capacity check run carries -e XMPP_API_ENABLED=false and prints CAPACITY PASS with 0 Post-commit step failed lines"
    requirement: "XMPP-10"
    verification:
      - kind: integration
        ref: "docker compose -p chat-capacity run --rm --no-deps -e XMPP_API_ENABLED=false backend python -m app.capacity"
        status: pass
    human_judgment: false
  - id: D3
    description: "Phase gate on one tree: pytest, ruff, mypy, compose up --wait with ejabberd healthy, xmpp-smoke"
    requirement: "XMPP-04"
    verification:
      - kind: integration
        ref: "uv --directory backend run pytest -x -q (989 passed); docker compose run --rm --build xmpp-smoke (XMPP SMOKE OK)"
        status: pass
    human_judgment: false
  - id: D4
    description: "Real desktop Jabber client follows the README (login, wrong password refused, friend chat, join general), user confirms the separate-histories reading of XMPP-03 and the six known-limit lines"
    requirement: "XMPP-03"
    verification: []
    human_judgment: true
    rationale: "Needs a real desktop client and the user's confirmation of the D-25 reading; harvested at end-of-phase verification (human_verify_mode end-of-phase)"
duration: 11min
completed: 2026-11-29
status: complete
---

# Phase 9 Plan 10: README Jabber section and phase gate Summary

**README documents Jabber client setup (Gajim, Profanity, hosts fallback), the shared and separate behaviour versus the web app, and the phase gate passes on one tree: 989 tests, healthy ejabberd, XMPP SMOKE OK, CAPACITY PASS.**

## Performance

- **Duration:** 11 min
- **Started:** 2026-11-29T12:52:14Z
- **Completed:** 2026-11-29T13:03:10Z
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments

- Ports table has the 5222 row with `XMPP_PORT`.
- New `## Jabber` section between Capacity check and Interpretations and known limits.
- Six Jabber lines (separate histories, separate presence both ways, Sessions web only, reset and deletion end Jabber while change and Sign out do not, five-failure 5 minute lockout, offline messages but no archive).
- Capacity check run command carries `-e XMPP_API_ENABLED=false`.

## Task Commits

1. **Task 1: README Jabber port, section and limits** - `77d769d` (docs)
2. **Task 2: Phase gate** - no code change; gate evidence below

**Plan metadata:** the docs commit that adds this SUMMARY.

## Gate evidence (Task 2)

- **Host:** macOS 26.6.2 (Darwin 25.6.0), Apple M4, arm64; Docker server 29.8.2 linux/arm64.
- **pytest:** `989 passed, 4 warnings in 90.64s (0:01:30)`; `ruff check .` all checks passed; `mypy app` no issues in 102 source files.
- **Compose:** `docker compose up -d --build --wait` exit 0 (build cache warm, not a from-scratch build); ejabberd health `healthy`.
- **Smoke:** `docker compose run --rm --build xmpp-smoke` exit 0, every line `ok`, final line `XMPP SMOKE OK`.
- **Capacity (three README commands, run on this tree):** `CAPACITY PASS`; 144171 of 144171 deliveries, latency p50 13 ms, p99 33 ms, max 187 ms, 300 of 300 sockets open, 0 closed with 1013. `Post-commit step failed` lines: 0. Wall time 418 s against 413 s in the 08-07 run. The capacity project was removed by `down -v`.

## Files Created/Modified

- `README.md` - Ports row, Jabber section, six Jabber known-limit lines, capacity run flag

## Decisions Made

The XMPP-03 limit line cites "reading of XMPP-03" rather than a source-document section number, because the Jabber section number of the source document is not in the planning files read.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## Pending Human Check

The Task 2 human check (real Gajim or Profanity login as alice, wrong password refused, friend chat both ways, browse and join general, user confirmation of the D-25 reading and of the six known-limit lines) was not run: it needs a desktop client and the user. It stays open for the end-of-phase UAT. The Gajim and Profanity steps in the README were written from the client documentation recalled by the executor and are verified only by that check (D-33 asks for verified examples).

## Known Stubs

None.

## Threat Flags

None.

## Next Phase Readiness

Phase 9 plans are all executed. Phase verification and the human UAT remain.

## Self-Check: PASSED

- `README.md` contains `## Jabber`, the `XMPP_PORT` row and the capacity flag (counts 1, 2, 1 verified).
- Commit `77d769d` is an ancestor of HEAD.
