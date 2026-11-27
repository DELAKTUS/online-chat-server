---
phase: 02-realtime-room-chat
plan: 09
subsystem: api
tags: [openapi, openapi-typescript, websocket, nginx, explain, postgres, k029]

requires:
  - phase: 02-realtime-room-chat
    provides: ServerEvent schemas, /ws endpoint, rooms, chats, messages and sessions REST surface, repositories under test
provides:
  - ChatAPI(FastAPI) whose openapi() publishes components.schemas.ServerEvent as a discriminated union on type
  - frontend/src/api/schema.d.ts regenerated with every Phase 2 REST path and the four server events
  - scripts/ws_smoke.py end-to-end socket smoke through nginx
  - scripts/explain_plans.py rolled-back K029 plan check of the Phase 2 list, count and history queries
affects: [02-10, 02-11, 02-12, 02-13, 02-14, 02-15, 02-16, phase-08-seed]

actuals:
  tokens: 9000
  tasks: 3
  commits: 3
plan_head_before: 45bc1dfadcd238665ce668e63fa345fb9fcd31b1
plan_head_after: fb1bf2513e24c920fe1f057584ae9c31afcdb7f3

tech-stack:
  added: []
  patterns: [openapi() method override that extends the cached FastAPI schema once, verification scripts piped over stdin into the backend container, EXPLAIN of statements captured from before_cursor_execute so the check cannot drift from the repository code]

key-files:
  created:
    - backend/tests/test_openapi.py
    - scripts/ws_smoke.py
    - scripts/explain_plans.py
  modified:
    - backend/app/main.py
    - frontend/src/api/schema.d.ts

key-decisions:
  - "ChatAPI.openapi() calls super().openapi() and adds ServerEvent only when absent, instead of rebuilding the schema with get_openapi: FastAPI's own caching and arguments stay in one place"
  - "explain_plans.py seeds each user into 10 rooms on top of the plan's counts: at one extra room per user chat_members has about 6,000 rows and the planner correctly seq-scans it for a page containing the 1,000-member room"

requirements-completed: [MSG-09, MSG-10, PERF-04, SESS-02]

coverage:
  - id: D1
    description: "OpenAPI components.schemas.ServerEvent is a discriminated union on type over MessageCreated, MemberJoined, MemberLeft and MembershipRevoked, and gen:api writes it with every Phase 2 REST path into schema.d.ts"
    requirement: MSG-10
    verification:
      - kind: unit
        ref: "backend/tests/test_openapi.py#test_server_event_union_published"
        status: pass
      - kind: other
        ref: "npm --prefix frontend run gen:api && grep -c 'ServerEvent:' frontend/src/api/schema.d.ts"
        status: pass
    human_judgment: false
  - id: D2
    description: "A message sent to a public room reaches another member's socket through nginx as message.created with the same text, emoji and line break, in 0.02 s"
    requirement: MSG-09
    verification:
      - kind: e2e
        ref: "scripts/ws_smoke.py (WS SMOKE OK)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Logging out one session by id closes that session's socket with 4401, and a handshake with a foreign Origin is refused with 403"
    requirement: SESS-02
    verification:
      - kind: e2e
        ref: "scripts/ws_smoke.py (A2's socket closed with 4401, foreign Origin refused)"
        status: pass
    human_judgment: false
  - id: D4
    description: "The messages count in the compose database is identical and non-zero across docker compose stop and up"
    requirement: PERF-04
    verification:
      - kind: e2e
        ref: "ws_smoke then docker compose stop/up --wait: PERF-04 OK 3"
        status: pass
    human_judgment: true
    rationale: "A restart proves the named volume keeps rows; 'for years' is not measured"
  - id: D5
    description: "On seeded data (5,000 users, 2,000 rooms, one room with 1,000 members and 10,500 messages) every Phase 2 list, count, membership, ban and history query plans without Seq Scan on messages or chat_members and with Batches 1"
    requirement: MSG-10
    verification:
      - kind: other
        ref: "scripts/explain_plans.py (EXPLAIN OK, users count unchanged)"
        status: pass
    human_judgment: false

duration: 5min
completed: 2026-11-28
status: complete
---

# Phase 02 Plan 09: Event contract and stack verification Summary

**ServerEvent published as an OpenAPI discriminated union and generated into schema.d.ts, with a through-nginx socket smoke (0.02 s delivery, 4401 on session logout, foreign Origin refused), a restart persistence check, and a rolled-back K029 plan check that is clean on seeded data**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-27T22:35:05Z
- **Completed:** 2026-11-27T22:40:00Z
- **Tasks:** 3
- **Files modified:** 5

## Accomplishments
- `ChatAPI.openapi()` adds `ServerEvent` and its member schemas to `components.schemas`; `npm run gen:api` emits `ServerEvent:` plus the sessions DELETE and rooms paths; lint and build pass with the regenerated types.
- `scripts/ws_smoke.py` runs inside the backend container against `http://web`: B's socket received `message.created` with identical text and `client_msg_id` in 0.020 to 0.029 s; `DELETE /sessions/{id}` closed A2's socket with 4401; Origin `http://evil.test` got 403.
- Restart check: messages count 3 before `docker compose stop` and 3 after `up --wait` (PERF-04 OK 3).
- `scripts/explain_plans.py` prints EXPLAIN (ANALYZE, BUFFERS) of 13 repository methods on seeded data and exits 1 on a rule-table hit; the compose users count was 17 before and after.

## K029 plan record

Seed: 5,000 users, 2,000 public rooms, one room with 1,002 members and 10,500 messages, each user in 10 rooms (about 50,000 chat_members rows), 13 bans, then ANALYZE. Final run:

| Query | Scan nodes on the scoped tables | Execution |
|-------|----------------------------------|-----------|
| members of the 1,000-member room | Bitmap Index Scan pk_chat_members (rows 1,033), Index Scan rooms_pkey; Hash Join to a Seq Scan on users (5,015 rows, 1,033 needed) | 0.71 ms |
| history, newest page | Index Scan Backward uq_messages_chat_seq (51 rows) | 0.08 ms |
| history, before_seq 120 | Bitmap Index Scan uq_messages_chat_seq (119 rows) | 0.10 ms |
| resync, after_seq 10400 | Bitmap Index Scan uq_messages_chat_seq (100 rows) | 0.11 ms |
| catalog page, search | Seq Scan on rooms (111 rows) and a Seq Scan on users for the owner join | 1.24 ms |
| catalog count, search | Seq Scan on rooms (111 rows) | 0.88 ms |
| catalog page, no search | Index Scan uq_rooms_name (51 rows), Index Scan users_pkey x51 | 0.09 ms |
| catalog count, no search | Seq Scan on rooms (2,004 rows) | 0.18 ms |
| member counts of a page of 50 | Bitmap Index Scan pk_chat_members (2,309 rows), HashAggregate | 0.39 ms |
| membership of a page | Bitmap Index Scan ix_chat_members_user_id | 0.02 ms |
| bans of a page | Seq Scan on room_bans (13-row table) | 0.005 ms |
| chat list of a member in 59 rooms | Bitmap Index Scan ix_chat_members_user_id, Index Scan rooms_pkey x59, Seq Scan on chats (2,004 rows) | 0.23 ms |
| chat ids of a member | Bitmap Index Scan ix_chat_members_user_id (59 rows) | 0.02 ms |

No plan shows Seq Scan on messages or chat_members, `temp written`, or Batches above 1. Row estimates against actuals: the nodes beyond 10x are LIMIT-truncated inputs (history newest page estimated 10,500 against 51 actual, catalog page without search 2,004 against 51) and two non-join nodes (membership-of-a-page bitmap scan 3 estimated against 50 actual; the member-count HashAggregate 1,391 groups against 50); no join input is misestimated. Seq Scans that remain are on rooms, users, chats and room_bans, none of which the rule table names. The catalog page with a search term hashes all users for the owner join; at this scale it costs 1.2 ms and the search scan on rooms (ILIKE with a leading wildcard has no index) dominates, so it stays as is.

## Task Commits

1. **Task 1: Event union in OpenAPI and regenerated SPA types** - `03e7048` (feat)
2. **Task 2: Socket smoke through nginx and the restart persistence check** - `b629dd7` (test)
3. **Task 3: K029 query-plan check on seeded data** - `fb1bf25` (test)

**Plan metadata:** committed with this SUMMARY (docs: complete plan)

## Files Created/Modified
- `backend/app/main.py` - `ChatAPI(FastAPI)` with the `openapi()` override; `app = ChatAPI(...)`
- `backend/tests/test_openapi.py` - union members, discriminator mapping and per-member `type` const
- `frontend/src/api/schema.d.ts` - regenerated, +583 lines
- `scripts/ws_smoke.py` - register, two sessions for A, room, join, socket delivery, 4401, foreign Origin
- `scripts/explain_plans.py` - rolled-back seed, statement capture, EXPLAIN, rule-table assertions

## Decisions Made
- The override extends `super().openapi()` rather than rebuilding with `get_openapi`, which keeps FastAPI's caching and metadata arguments and needs no mypy ignore.
- The seed density (10 rooms per user) is stated in the script constants. The first run used one extra room per user: `member counts of a page` then planned a Seq Scan on chat_members, reading 1,198 of about 6,000 rows because the page held the 1,000-member room and a fifth of the table matched. That plan was correct for that table size, not a missing scope filter; at about 50,000 rows the same query uses a Bitmap Index Scan. Phase 8 reruns the script on the real demo data, which is the check that matters.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] ws_smoke treated the first frame on A2's socket as the close**
- **Found during:** Task 2
- **Issue:** A2 belongs to the same user as A1, so its socket also receives `message.created`; the first `recv()` returned that event and the script reported the socket as open
- **Fix:** drain frames until `ConnectionClosed`, fail only on a 2 s timeout
- **Files modified:** scripts/ws_smoke.py
- **Verification:** WS SMOKE OK
- **Committed in:** b629dd7

**2. [Rule 1 - Bug] explain_plans seed density produced a Seq Scan on chat_members**
- **Found during:** Task 3
- **Issue:** see Decisions Made
- **Fix:** seed each user into 10 rooms in one set-based statement
- **Files modified:** scripts/explain_plans.py
- **Verification:** EXPLAIN OK, no FORBIDDEN node in any of 13 plans
- **Committed in:** fb1bf25

---

**Total deviations:** 2 auto-fixed (2 bugs in the new scripts)
**Impact on plan:** none on the application code; both were script defects found by running them.

## Issues Encountered
- Sequences advance on every explain_plans run (rolled-back inserts still consume ids); no rows persist, users count unchanged at 17.
- ws_smoke leaves two users and one public room per run on the compose database (accepted, T-02-29).

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plans 10 onward can import `components["schemas"]["ServerEvent"]` from `src/api/schema.d.ts`.
- Phase 8 must rerun `scripts/explain_plans.py` and the K029 read on the demo data.

## Threat Flags
None.

## Self-Check: PASSED
