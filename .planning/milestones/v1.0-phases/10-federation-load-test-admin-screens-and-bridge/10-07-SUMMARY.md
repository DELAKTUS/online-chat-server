---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 07
subsystem: xmpp
tags: [loadtest, slixmpp, ejabberd, docker-compose, federation]

requires:
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: two federated ejabberd servers, shared slixmpp connect module with register_peer_account (plans 01-04)
provides:
  - "docker compose run --rm loadtest: one command that runs 50 clients on each Jabber server both ways and exits with the test result"
  - "python -m app.loadtest_accounts: idempotent loadtest-a-001..050 web users through AuthService.create_user"
  - "summarize and report: 30 s per-message loss rule, nearest-rank latency percentiles, non-zero exit on failed login, lost message or short send"
affects: [10-08, 10-09, 10-10, 10-11, readme]

actuals:
  tokens: 3800
  tasks: 2
  commits: 2
plan_head_before: c5f3018b6711ec59310411e930fb30105073dfed
plan_head_after: 52ba8fefbbf44bb90f9ee17ccd042840118e8ad9

tech-stack:
  added: []
  patterns:
    - "profiled one-shot dependency gates a run: depends_on service_completed_successfully plus both ejabberds service_healthy"
    - "report math in pure functions (summarize, report) tested with stdlib unittest and redirect_stdout"

key-files:
  created:
    - backend/app/loadtest_accounts.py
    - backend/tests/test_loadtest_accounts.py
    - xmpp/client/chat_xmpp/loadtest.py
    - xmpp/client/tests/test_loadtest.py
  modified:
    - backend/app/core/config.py
    - docker-compose.yml

key-decisions:
  - "A failed login counts against the sending side's block; a short send also fails the direction, so a failed login on the receiving side still exits non-zero"
  - "Latencies are reported as whole milliseconds (rounded nearest-rank values)"
  - "LOADTEST_CLIENTS sets both the A-side account count and the driver default --clients"

patterns-established:
  - "Load-test accounts are created below the rate limiter through the shared user-creation function, never the public sign-up route"

requirements-completed: [XMPP-06]

coverage:
  - id: D1
    description: "docker compose run --rm loadtest creates accounts, runs 50 clients per server both ways, prints the report and exits 0"
    requirement: XMPP-06
    verification:
      - kind: e2e
        ref: "docker compose run --rm --build loadtest (A to B and B to A: sent 500, delivered 500, lost 0, logins failed 0, RESULT: PASS, exit 0)"
        status: pass
    human_judgment: false
  - id: D2
    description: "A-side accounts are created idempotently through the shared creation function; retired and email-taken names stop the command naming them"
    requirement: XMPP-06
    verification:
      - kind: unit
        ref: "backend/tests/test_loadtest_accounts.py (4 tests)"
        status: pass
    human_judgment: false
  - id: D3
    description: "The 30 s loss rule, percentiles and every non-zero exit are pinned by unit tests"
    requirement: XMPP-06
    verification:
      - kind: unit
        ref: "xmpp/client/tests/test_loadtest.py (9 tests)"
        status: pass
    human_judgment: false
  - id: D4
    description: "Plain docker compose up starts neither loadtest service"
    requirement: XMPP-06
    verification:
      - kind: other
        ref: "docker compose config --services | grep -c '^loadtest' prints 0"
        status: pass
    human_judgment: false

duration: 5min
completed: 2026-11-30
status: complete
---

# Phase 10 Plan 07: Load Test Summary

**One command, `docker compose run --rm loadtest`, creates the load-test accounts, drives 50 slixmpp clients on each ejabberd server in both directions and exits non-zero on any failed login, lost message or short send.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-29T20:37:25Z
- **Completed:** 2026-11-29T20:42:30Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- `loadtest-accounts` (backend image, `python -m app.loadtest_accounts`) creates `loadtest-a-001..050` through `AuthService.create_user`; a second run creates none. `LOADTEST_PASSWORD` and `LOADTEST_CLIENTS` are settings.
- `chat_xmpp.loadtest` registers `loadtest-b-001..050` on B, ramps logins at 10 per second, sends 10 numbered messages per pair each way, applies the 30 s per-message loss rule and prints one block per direction plus `RESULT: PASS|FAIL`.
- Live run against the compose stack: both directions sent 500, delivered 500, lost 0, logins failed 0; first run p99 234 ms (A to B) and 166 ms (B to A), second run p99 24 ms; exit 0. `docker compose config --services` lists neither loadtest service.

## Task Commits

1. **Task 1: tracer, account CLI, driver, compose services** - `0e0d297` (feat)
2. **Task 2: report math and exit-code unit tests** - `52ba8fe` (test)

## Files Created/Modified

- `backend/app/loadtest_accounts.py` - idempotent A-side accounts, exits 1 naming a conflicting name
- `backend/tests/test_loadtest_accounts.py` - create, rerun, retired name, taken email
- `backend/app/core/config.py` - `LOADTEST_PASSWORD`, `LOADTEST_CLIENTS`
- `xmpp/client/chat_xmpp/loadtest.py` - driver, `summarize`, `report`
- `xmpp/client/tests/test_loadtest.py` - nine unittest cases
- `docker-compose.yml` - `loadtest` and `loadtest-accounts` under profile `loadtest`

## K020 proof (Task 2)

Each mutation applied to `loadtest.py`, suite run, code restored:

| Mutation | Failing test |
|----------|--------------|
| every received message counted as delivered | `test_a_message_later_than_thirty_seconds_is_lost_and_left_out_of_the_percentiles` |
| linear-interpolation percentile | `test_nearest_rank_percentiles` (fails on p50 505 vs 500) |
| `report` ignores logins failed | `test_a_failed_login_fails_even_with_nothing_lost` |
| `report` ignores sent versus expected | `test_a_direction_that_sent_nothing_fails` and `test_a_short_send_fails_even_with_nothing_lost` |

## Decisions Made

- The "logins ok / failed" line in each block counts the sending side's logins (A for "A to B", B for "B to A"), labelled "sender logins". A failed login on the receiving side still fails the direction through the short-send check.
- Latencies print as whole milliseconds.

## Deviations from Plan

None - plan executed exactly as written. The linear-interpolation mutation fails the percentile test on p50 rather than p95; the test is the same one the plan names.

## Issues Encountered

None.

## Verification

- `uv --directory backend run pytest tests/test_loadtest_accounts.py tests/test_seed.py`: 15 passed
- `ruff check . ../xmpp/client` and `mypy app`: clean
- `docker compose --profile loadtest config`: loadtest depends_on is exactly ejabberd and ejabberd-b service_healthy plus loadtest-accounts service_completed_successfully
- `docker compose up -d --build --wait` then `docker compose run --rm --build loadtest`: RESULT: PASS, exit 0 (run twice)
- `python -m unittest discover -s tests` in `xmpp/client`: 9 tests OK

## Known Stubs

None.

## Threat Flags

None. The shared known password (T-10-16) is accepted in the plan and set through `LOADTEST_PASSWORD`.

## Next Phase Readiness

Ready for 10-08. The README must tell reviewers to wait for both Jabber servers to be healthy and to set `LOADTEST_CLIENTS` when raising `--clients`.

## Self-Check: PASSED

All six files exist; commits `0e0d297` and `52ba8fe` are on the branch.
