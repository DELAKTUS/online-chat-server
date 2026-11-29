---
phase: 08-account-deletion-and-release-readiness
plan: 07
subsystem: testing
tags: [capacity, websocket, uvloop, websockets, docker-compose, fastapi]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: create_user (plan 03) and the throwaway-safe compose stack (plan 02)
provides:
  - AuthService.issue_session shared by login and the capacity setup
  - python -m app.capacity, a repeatable 300-user, 1000-member, 20-rooms-and-50-friends check with a pass/fail verdict
  - one recorded passing run with latency numbers and hardware for the verification report and README
affects: [08-verification, readme, release-readiness]

actuals:
  tokens: 4700
  tasks: 3
  commits: 12

plan_head_before: e3b5f4a7f65518b199066c7e959feb80425d22ad
plan_head_after: 27725d1b75e78907551578b194735f3341106390

tech-stack:
  added: []
  patterns:
    - "capacity data shape built through the route services, never bulk SQL"
    - "one monotonic loop clock for send stamps and receive stamps"

key-files:
  created:
    - backend/app/capacity.py
    - backend/tests/test_services/test_auth.py
  modified:
    - backend/app/services/auth.py

key-decisions:
  - "Sockets arrive at 10 per second in the check: a simultaneous arrival of 300 users queues about 300 presence frames per socket, over the 256-frame hub queue, and closes every socket with 1013"
  - "Steady sends alternate between a random room and a random dialog (half each) so rooms are not drowned by 7,500 dialogs"
  - "A delivery shortfall, a max latency of 3.000 s or more, any 1013 close, or any failed bootstrap, member-list or send call fails the run"

patterns-established:
  - "Throwaway compose project chat-capacity on WEB_PORT 18080, ended with down -v, never touching the reviewer's database"

requirements-completed: [PERF-01, PERF-02, PERF-03]

duration: 21min
completed: 2026-11-29
status: complete
---

# Phase 08 Plan 07: Capacity Check Summary

**Repeatable capacity check (300 live sockets through nginx, a 1000-member room, ~20 rooms and 50 friends per user) that passed: 141,295 of 141,295 deliveries, p99 47 ms, max 115 ms, zero 1013 closes.**

## Performance

- **Duration:** 21 min of agent time, plus a 413 s passing capacity run and a 388 s failed first run
- **Started:** 2026-11-29T09:30:49Z
- **Completed:** 2026-11-29T09:52:00Z
- **Tasks:** 3
- **Files modified:** 3

## Accomplishments

- `AuthService.issue_session(db, *, user_id, user_agent, ip, keep_signed_in) -> str` holds the label, lifetime, expired-purge and insert that `login` used to inline; it flushes and never commits. `login` keeps its limiters and password check, calls it and commits. All 44 auth, session and service tests pass unchanged.
- `python -m app.capacity` builds 1000 users, public room `big` with all 1000 members, 100 rooms of about 57 members (each connected user in about 19 plus its own), and 7,500 friendships with a dialog each (exactly 50 friends per connected user), all through `auth_service`, `room_service` and `friend_request_service`. Sessions come from `issue_session`, are committed, and every token is resolved from a new database connection before the first handshake.
- 300 real `/ws` sockets through nginx (`ws://web/ws`, Origin `http://web`, session cookie) send the activity frame every 5 s, load the bootstrap (`/users/me`, `/chats/`, `/invitations/`, `/friend-requests/`, `/presence/`) and the 1000-member list once, then take 300 s of load: about 10 sends per second across rooms and dialogs, plus a 20-message burst into `big` every 30 s, then a 10 s drain.
- `--smoke` runs the same path at 5 users, 3 sockets and 2 rooms and logs `CAPACITY SMOKE PASS` in a few minutes with the image build.

## Recorded passing run (D-20, D-24)

Command (from the repository root):

```
export WEB_PORT=18080; docker compose -p chat-capacity up -d --build --wait web && docker compose -p chat-capacity run --rm --no-deps backend python -m app.capacity; s=$?; docker compose -p chat-capacity down -v; exit $s
```

Report:

```
setup done: 1000 users, 101 rooms, 7500 friendships, 300 sessions
bootstrap: p50 423 ms, max 585 ms; member list: p50 200 ms, max 326 ms
load: 300 s at about 10 sends per second, a burst of 20 into the big room every 30 s
messages sent 3102, deliveries expected 141295, delivered 141295
latency p50 16 ms, p99 47 ms, max 115 ms
sockets open 300 of 300, closed with 1013 0, client max loop lag 36 ms
CAPACITY PASS
exit=0 wall=413s
```

- **Wall time:** 413 s for the whole command (image build cached, stack up, setup, 30 s socket ramp, 300 s load, 10 s drain, `down -v`).
- **Docker VM:** `10 CPUs 4106346496 bytes aarch64` (`docker info --format '{{.NCPU}} CPUs {{.MemTotal}} bytes {{.Architecture}}'`).
- **Host:** Apple M4, 16 GiB (`sysctl -n machdep.cpu.brand_string`, `hw.memsize`).
- Client max loop lag 36 ms against a 115 ms max delivery latency: the measurement is not distorted by the client.
- `docker compose -p chat-capacity ps -q` prints nothing after the run.

## Task Commits

1. **Task 1: issue_session shared by login and the capacity setup** - `51ca833` (test, RED), `0052e8a` (feat, GREEN)
2. **Task 2: setup through services, sessions, 300 sockets, bootstrap, --smoke** - `5a7da48` (feat)
3. **Task 3: load, measurement and verdict** - `27725d1` (feat)

**Plan metadata:** the docs(08-07) commit that carries this file.

## TDD Gate Compliance

Task 1: RED `51ca833` failed on `AttributeError: 'AuthService' object has no attribute 'issue_session'` (the named test, before any implementation); GREEN `0052e8a` passes the test and the 44 existing auth, session and service tests. No refactor commit.

## Files Created/Modified

- `backend/app/services/auth.py` - `issue_session` extracted from `login`.
- `backend/tests/test_services/test_auth.py` - flushes a resolvable session without committing; short and remembered lifetimes; "Unknown browser" label.
- `backend/app/capacity.py` - the capacity check.

## Decisions Made

- Arrival ramp of 10 sockets per second (see deviation 1). Not a server setting change (D-22): limiter, hashing and queue settings are all at their defaults in the passing run.
- Expected deliveries per message count every connected member of the chat, the sender included, taken from each client's own `GET /api/v1/chats/`; the sender does receive its own `message.created`.
- Percentiles are nearest-rank on the sorted sample; 3 s is a strict bound (equality fails).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Check opened all 300 sockets and sent every first activity frame at once**
- **Found during:** Task 3 (first full run)
- **Issue:** The first full run failed: `messages sent 3075, deliveries expected 141214, delivered 0`, `sockets open 0 of 300, closed with 1013 300`, `CAPACITY FAIL`. Every socket subscribes to `chat:big`, so each of the 300 users coming online publishes one `presence.changed` to all 300 sockets: about 300 frames per socket, over the 256-frame `Connection.queue`, and `Hub._deliver` closes a full non-droppable queue with 1013. The check's arrival pattern, not the load, caused it.
- **Fix:** Sockets now arrive at 10 per second (`ARRIVALS_PER_SECOND`), each sending its first activity frame on connect; a 1-line comment records why. No server, limiter, hashing or queue setting changed.
- **Files modified:** backend/app/capacity.py
- **Verification:** second full run passed (report above); `--smoke` still passes.
- **Committed in:** 27725d1 (folded into the Task 3 commit; the failed run happened before it)

---

**Total deviations:** 1 auto-fixed (1 bug in the check's own client).
**Impact on plan:** Plan intent intact: 300 simultaneous sockets, steady state, 1000-member room. The failed run is recorded here, not hidden; it is also the one extra long run the plan asked not to repeat, taken after a read of the report and a diagnosis.

## Issues Encountered

- The first full run failed (above), wall time 388 s.
- Observed server limit, not fixed (outside this plan, D-22 forbids tuning): if all 300 users reconnect within the same instant, for example after a backend restart, each socket is sent about 300 presence frames at once and the 256-frame queue closes them with 1013. The SPA reconnects with backoff, and the stated scale (300 simultaneous users) holds when arrivals are spread. Logged in `deferred-items.md`.
- `commits: 12` in the frontmatter is the measured `rev-list` count from the ledger; 8 of the 12 are commits a concurrent session made on the shared branch while this plan ran. The plan's own commits are the 4 above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- The recorded numbers and hardware line above are ready for the README and the verification report.
- Rerun: the two compose commands above (`--smoke` for the short check).

## Self-Check: PASSED

- backend/app/capacity.py, backend/tests/test_services/test_auth.py, backend/app/services/auth.py present.
- Commits 51ca833, 0052e8a, 5a7da48, 27725d1 reachable from HEAD.
- `uv --directory backend run pytest -x -q`: 897 passed; ruff check, ruff format --check and mypy app clean.
- Acceptance greps: `async def issue_session` 1, `self.issue_session(` 1, `CAPACITY PASS` 1, `CAPACITY SMOKE PASS` 1, `issue_session`/`session_service.resolve`/`run_in_executor` >= 1, `logger.` >= 3, `FRIEND_OFFSETS` and `ROOMS_PER_USER` >= 2; `docker compose -p chat-capacity ps -q` empty.
