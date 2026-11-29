---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 08
subsystem: docs
tags: [readme, federation, loadtest, admin, xmpp]

requires:
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: second ejabberd, load test command, admin endpoints and screens (plans 01-07)
provides:
  - "README Ports, Credentials, Jabber (second server, load test, admin screens, supported level table) and Interpretations rows for Phase 10"
  - "XMPP-04 narrowed to a.chat.test senders with the b.chat.test exemption"
  - "Success criteria 1 to 4 recorded green on one run before the bridge time box"
affects: [10-09, 10-10, 10-11]

actuals:
  tokens: 2285
  tasks: 2
  commits: 1
plan_head_before: acff70fa30e4bca4607c74769f8c107500a30ef9
plan_head_after: 42673a554bd3601e88062c97d80964a32e1d30eb

tech-stack:
  added: []
  patterns: []

key-files:
  created: []
  modified:
    - README.md
    - .planning/REQUIREMENTS.md

key-decisions:
  - "Support-level table lives in a Jabber subsection titled Supported Jabber level, with the incidental archive listed as not supported and explained under Interpretations"
  - "Example load-test block in the README is a real run, not hand-written"

patterns-established: []

requirements-completed: [XMPP-05, XMPP-06, XMPP-07, XMPP-11]

coverage:
  - id: D1
    description: "A reviewer finds server B, the load test, the site admin, the supported Jabber level, that web rooms are not bridged, and every interpretation in the README"
    requirement: XMPP-11
    verification:
      - kind: other
        ref: "plan Task 1 automated grep chain exits 0; XMPP-14 count 0"
        status: pass
    human_judgment: true
    rationale: "Wording accuracy and reviewer readability need a human read"
  - id: D2
    description: "XMPP-04 states the b.chat.test exemption"
    requirement: XMPP-07
    verification:
      - kind: other
        ref: "grep XMPP-04 .planning/REQUIREMENTS.md | grep b.chat.test"
        status: pass
    human_judgment: false
  - id: D3
    description: "Success criteria 1 to 4 pass on one fresh run"
    requirement: XMPP-06
    verification:
      - kind: e2e
        ref: "backend pytest, frontend vitest, lint, build, xmpp-smoke, docker compose run --rm loadtest, admin endpoint curl checks (2026-11-29T20:49:45Z to 20:51:33Z)"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-29
status: complete
---

# Phase 10 Plan 08: README and Gate Summary

**README now covers ejabberd-b, the site admin and load-test credentials, the load test, the Admin screens, a Jabber support-level table and every Phase 10 interpretation; XMPP-04 carries the peer exemption; the full gate is green on one run.**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-29T20:46:00Z
- **Completed:** 2026-11-29T20:52:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Ports row `ejabberd-b | 5223 | XMPP_B_C2S_PORT`; Credentials rows for `admin@chat.test` / `admin12345` and `loadtest-a-001..050` / `loadtest-pass-1`; sentence on the Admin item and fresh-volume ADMIN_* behaviour.
- Jabber: Second server (host, port, certificate, `ejabberdctl register`, no friendship needed), Load test (command, health precondition, flags, `LOADTEST_CLIENTS`, sender-logins note, real report block, exit code), Admin screens, Supported Jabber level table (bridge, cross-server contacts, cross-server rooms, archive/carbons/resumption/typing all not supported).
- Interpretations: offline messages plus incidental archive (not a supported feature), peer-domain exemption naming XMPP-04, Messages out/in meaning, IP address column, server-A-only dashboard, ADMIN_* fresh volume and retired admin name, load-test accounts, web rooms not bridged with separate histories.
- `.planning/REQUIREMENTS.md` XMPP-04 narrowed; checkbox and traceability row untouched.

## Task Commits

1. **Task 1: README and REQUIREMENTS** - `42673a5` (docs)
2. **Task 2: gate run** - no files changed, no commit

## Gate run (Task 2), recorded 2026-11-29T20:49:45Z to 20:51:33Z

| Step | Result |
|------|--------|
| backend `pytest -q` | 1034 passed in 117 s |
| frontend `npm test` | 30 files, 549 tests passed |
| frontend lint (biome) | 94 files, clean |
| frontend build | built in 224 ms |
| `docker compose up -d --build --wait` | all six services healthy |
| `docker compose run --rm --build xmpp-smoke` | XMPP SMOKE OK |
| `docker compose run --rm loadtest` | A to B and B to A: sent 500, delivered 500, lost 0, logins failed 0; RESULT: PASS, exit 0 |
| admin@chat.test | login ok; connections 200 with `links`; federation 200 with a `b.chat.test` row |
| loadtest-a-001 (ordinary user) | login ok; connections 403; federation 403 |

The bridge time box (D-29) may open after 2026-11-29T20:51:33Z.

## Decisions Made

- The example output block is a real run of the command, so the README matches what a reviewer will see.
- The load-test example with a higher client count is `LOADTEST_CLIENTS=100 docker compose run --rm loadtest --clients 100`, following the 10-07 note.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. Observation: the federation response also lists a `c.chat.test` row (0 in, 3 out) produced by the smoke test's refused non-peer message; it is expected under the "Messages out counts messages that were not accepted" interpretation.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Threat Flags

None.

## Next Phase Readiness

Ready for 10-09 (bridge). The README already states the supported level without the bridge; if the bridge ships, 10-09 or 10-11 flips the "Web and Jabber messages are bridged" row.

## Self-Check: PASSED

README.md and .planning/REQUIREMENTS.md modified; commit 42673a5 on the branch; all plan grep gates pass.
