---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 05
subsystem: api
tags: [fastapi, ejabberd, xmpp, admin, postgres, mam]

requires:
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: users.is_admin and the site admin seed (plan 03)
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: xmpp_client.connected_users_info, incoming_s2s_number, outgoing_s2s_number (plan 04)
provides:
  - policy.can_view_site_admin
  - GET /api/v1/admin/xmpp/connections (connected Jabber clients and s2s link counts of server A)
  - GET /api/v1/admin/xmpp/federation (per remote domain traffic in and out over three windows from archive rows)
  - xmpp_archive_repository.traffic_by_domain
affects: [10-06 admin page, 10-08 README]

actuals:
  tokens: 4300
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns:
    - "Read-only text() aggregate over a table owned by another system (ejabberd archive), vhost as the only bound parameter"
    - "Admin-only service methods start with require_site_admin before any outbound call"

key-files:
  created:
    - backend/app/schemas/admin.py
    - backend/app/services/admin.py
    - backend/app/api/v1/endpoints/admin.py
    - backend/app/repositories/xmpp_archive.py
    - backend/tests/test_api/test_admin.py
    - backend/tests/test_repositories/test_xmpp_archive.py
  modified:
    - backend/app/policy.py
    - backend/app/api/v1/api.py

key-decisions:
  - "The archive repository is one text() aggregate and no model and does not subclass BaseRepository: ejabberd owns the archive table and a model would make Alembic own it too (K001 deviation)"
  - "Clients are sorted by JID then resource in the service so the dashboard rows keep their place between 5-second refreshes"
  - "Link rows are labelled from XMPP_PEER_DOMAIN because ejabberd 26.09 has no command that lists s2s connections by domain"

patterns-established:
  - "Statistics direction comes from strpos over the stored stanza's from attribute, not a regular expression"

requirements-completed: [XMPP-08, XMPP-09]

coverage:
  - id: D1
    description: "GET /api/v1/admin/xmpp/connections lists Jabber sessions of server A (bare JID, resource, IP without ::ffff:, TLS, seconds connected) plus incoming and outgoing s2s rows labelled with XMPP_PEER_DOMAIN, ordered by JID then resource, empty list when nobody is connected"
    requirement: XMPP-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_admin.py#test_admin_reads_clients_built_from_the_server_answer"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_admin.py#test_two_sessions_of_one_user_are_two_rows_ordered_by_jid_then_resource"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_admin.py#test_no_connected_client_is_an_empty_list"
        status: pass
    human_judgment: false
  - id: D2
    description: "Only the site admin may call either admin endpoint: 401 anonymous, 403 other users with no ejabberd call, 503 'Jabber server unavailable' when ejabberd is unreachable (statistics included)"
    requirement: XMPP-08
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_admin.py#test_signed_in_user_who_is_not_the_site_admin_is_refused_without_a_server_call"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_admin.py#test_federation_is_503_without_reading_the_archive_when_the_server_is_down"
        status: pass
    human_judgment: false
  - id: D3
    description: "GET /api/v1/admin/xmpp/federation returns one row per remote domain with messages in and out for all time, last hour and last 5 minutes from archive rows, excluding the local vhost, its subdomains and group chat, plus server-wide s2s connection counts"
    requirement: XMPP-09
    verification:
      - kind: integration
        ref: "backend/tests/test_repositories/test_xmpp_archive.py#test_counts_split_by_direction_and_window"
        status: pass
      - kind: integration
        ref: "backend/tests/test_repositories/test_xmpp_archive.py#test_direction_follows_the_sender_not_the_row_order"
        status: pass
      - kind: integration
        ref: "backend/tests/test_repositories/test_xmpp_archive.py#test_local_domains_and_group_chat_are_not_remote_traffic"
        status: pass
      - kind: e2e
        ref: "docker compose run --rm xmpp-smoke, then GET /api/v1/admin/xmpp/federation as admin@chat.test returns a b.chat.test row"
        status: pass
    human_judgment: false
  - id: D4
    description: "The statistics aggregate is cheap enough to poll every 5 s at 1,000,000 archive rows (K029 plan check)"
    requirement: XMPP-09
    verification:
      - kind: other
        ref: "EXPLAIN (ANALYZE, BUFFERS) on a scratch database, recorded below: Batches 1, no temp written, 112 ms"
        status: pass
    human_judgment: false

duration: 8min
completed: 2026-11-30
status: complete
commits: 2
plan_head_before: da0d13f41ed736b8e13057b07ab50c8578d37c11
plan_head_after: 4e6d582719b34c13e095487225025674094dda04
---

# Phase 10 Plan 05: Admin API reads Summary

**Site-admin-only Jabber connection dashboard and per-domain federation traffic endpoints, with the statistics computed by one bound-parameter aggregate over ejabberd's archive rows (112 ms at 1,000,000 rows)**

## Performance

- **Duration:** 8 min
- **Started:** 2026-11-29T20:29:00Z
- **Completed:** 2026-11-29T20:37:00Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments

- `GET /api/v1/admin/xmpp/connections` answers 401, 403 or 200, and 503 "Jabber server unavailable" when ejabberd cannot be reached; clients come from `connected_users_info` (resource stripped from the JID, `::ffff:` stripped from the IP, TLS from the connection name, ordered by JID then resource) and two link rows carry the `incoming_s2s_number` and `outgoing_s2s_number` counts under the `XMPP_PEER_DOMAIN` label.
- `GET /api/v1/admin/xmpp/federation` returns `domains` (six counts each) plus both s2s connection counts; the two counts are read first so an unreachable ejabberd is a 503 before the archive is touched.
- Running stack check as admin@chat.test after the smoke run: connections body holds `links` (incoming 0, outgoing 1) and the federation body holds b.chat.test (2 in, 2 out) and c.chat.test (0 in, 2 out, the refused attempts RESEARCH Pitfall 2 describes). Anonymous access to the federation route answers 401.
- Backend suite: 1030 passed; ruff, ruff format and mypy clean.

## Task Commits

1. **Task 1: Connection dashboard endpoint for the site admin only** - `798b06c` (feat)
2. **Task 2: Federation traffic statistics from the archive, with the K029 plan check** - `4e6d582` (feat)

**Plan metadata:** added by the closing docs commit.

## Files Created/Modified

- `backend/app/policy.py` - `can_view_site_admin`
- `backend/app/schemas/admin.py` - ConnectedClient, S2SDirection, S2SLink, XmppConnections, DomainTraffic, FederationTraffic
- `backend/app/services/admin.py` - AdminService (require_site_admin, connections, federation_traffic), 403 and 503 mapping
- `backend/app/repositories/xmpp_archive.py` - FEDERATION_TRAFFIC text() statement and traffic_by_domain
- `backend/app/api/v1/endpoints/admin.py`, `backend/app/api/v1/api.py` - the two routes and router registration
- `backend/tests/test_api/test_admin.py`, `backend/tests/test_repositories/test_xmpp_archive.py` - 16 tests (archive table created from the 26.09.1 DDL inside the rolled-back test transaction)

## Decisions Made

- K001 deviation: `XmppArchiveRepository` does not subclass `BaseRepository` and no model exists for `archive`. ejabberd owns the table; a model would make Alembic own it too (RESEARCH Pitfall 3).
- The direction test is `strpos` over ` from='` plus the bare peer, as probed; a regular expression over the xml column was 12 to 20 times slower (S7).
- `connections` and `federation_traffic` each hold their own 503 mapping; the two blocks read different commands, so a shared helper would only wrap a try block.

## K029 plan record (Task 2)

Scratch database `k029_archive` in the compose db container (dropped afterwards, the real archive got no rows): archive table from the 26.09.1 DDL with its five indexes, 1,000,000 rows (100,000 remote: 50 peers on b.chat.test and c.chat.test, half incoming; 100,000 group rows on conference.a.chat.test; the rest local), timestamps spread over 30 days, then `ANALYZE archive`. The statement was run as a prepared statement with the vhost bound (`PREPARE traffic(text) ... EXECUTE traffic('a.chat.test')`); three runs took 154.9 ms (cold), 110.7 ms and 112.9 ms. The plan below is the third run.

```
 Finalize GroupAggregate  (cost=106543.16..106627.36 rows=252 width=80) (actual time=108.197..112.051 rows=2.00 loops=1)
   Group Key: (split_part(archive.bare_peer, '@'::text, 2))
   Buffers: shared hit=15939 read=28675
   ->  Gather Merge  (cost=106543.16..106613.62 rows=605 width=80) (actual time=108.188..112.041 rows=6.00 loops=1)
         Workers Planned: 2
         Workers Launched: 2
         Buffers: shared hit=15939 read=28675
         ->  Sort  (cost=105543.14..105543.77 rows=252 width=80) (actual time=100.309..100.310 rows=2.00 loops=3)
               Sort Key: (split_part(archive.bare_peer, '@'::text, 2))
               Sort Method: quicksort  Memory: 25kB
               Buffers: shared hit=15939 read=28675
               Worker 0:  Sort Method: quicksort  Memory: 25kB
               Worker 1:  Sort Method: quicksort  Memory: 25kB
               ->  Partial HashAggregate  (cost=105529.93..105533.08 rows=252 width=80) (actual time=100.288..100.289 rows=2.00 loops=3)
                     Group Key: split_part(archive.bare_peer, '@'::text, 2)
                     Batches: 1  Memory Usage: 48kB
                     Buffers: shared hit=15923 read=28675
                     Worker 0:  Batches: 1  Memory Usage: 48kB
                     Worker 1:  Batches: 1  Memory Usage: 48kB
                     ->  Parallel Seq Scan on archive  (cost=0.00..55004.07 rows=412456 width=271) (actual time=7.952..66.003 rows=33333.33 loops=3)
                           Filter: ((kind = 'chat'::text) AND (split_part(bare_peer, '@'::text, 2) <> ALL ('{"",a.chat.test}'::text[])) AND (split_part(bare_peer, '@'::text, 2) !~~ '%.a.chat.test'::text))
                           Rows Removed by Filter: 300000
                           Buffers: shared hit=15923 read=28675
 Planning Time: 0.122 ms
 JIT:
   Functions: 36
   Options: Inlining false, Optimization false, Expressions true, Deforming true
   Timing: Generation 2.494 ms (Deform 0.401 ms), Inlining 0.000 ms, Optimization 0.668 ms, Emission 22.877 ms, Total 26.039 ms
 Execution Time: 112.882 ms
(29 rows)
```

Acceptance: `Batches: 1` on the aggregate (and on both workers), no `temp written` anywhere, execution time 112.9 ms (under 500 ms).

| Plan node | Estimated rows | Actual rows (per loop) | Ratio |
|-----------|---------------:|-----------------------:|------:|
| Finalize GroupAggregate | 252 | 2 | 126x |
| Gather Merge | 605 | 6 | 101x |
| Sort | 252 | 2 | 126x |
| Partial HashAggregate | 252 | 2 | 126x |
| Parallel Seq Scan on archive | 412,456 | 33,333 | 12.4x |

Every ratio above 10x sits under the K029 exception the user confirmed at the 10-01 Task 1 checkpoint ("Confirm all"), recorded in 10-01-SUMMARY.md as "The K029 exception covers the Seq Scan and the row estimates": the remote-row filter selectivity (Seq Scan, 12.4x) and the group count per domain (the three aggregate nodes and the Gather Merge, 101x to 126x), both derived by Postgres from default expression selectivity and bare_peer's distinct count. The statement has no join, so no join choice depends on them. The Seq Scan itself is the same exception: no index avoids visiting every remote row (RESEARCH Pitfall 5).

## Deviations from Plan

None - plan executed exactly as written.

The repository tests were written together with the code rather than failing first; as a substitute, the direction and exclusion logic were mutation-checked (flipping `> 0` to `= 0` and neutralising the `NOT LIKE` subdomain filter each made tests fail). The mutation check exposed that a symmetric 3/3 scenario cannot detect a swapped direction, so `test_direction_follows_the_sender_not_the_row_order` was added (1 in, 2 out).

**Total deviations:** 0 auto-fixed.

## Issues Encountered

- ruff UP042 rejected `class S2SDirection(str, Enum)`; changed to `StrEnum`, which is what the other schema modules already use (the rule file still says `str, Enum`).
- The `Co-Authored-By` attribution line in the dispatch reminder conflicts with the user's global K026; K026 wins, so the commits carry no attribution trailer.

## Known Stubs

None.

## Threat Flags

None - both endpoints are the surface the plan's threat model (T-10-11 to T-10-13) already covers.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Plan 06 can render `XmppConnections` and `FederationTraffic` as they are. "Messages out" counts messages A's users sent to that domain whether or not the peer accepted them (RESEARCH Pitfall 2, visible as c.chat.test with 0 in and 2 out on the running stack); the page or README text (plan 06 / 08) must say so. The generated frontend API types were not regenerated in this plan.

## Self-Check: PASSED

- FOUND: backend/app/schemas/admin.py, backend/app/services/admin.py, backend/app/api/v1/endpoints/admin.py, backend/app/repositories/xmpp_archive.py, backend/tests/test_api/test_admin.py, backend/tests/test_repositories/test_xmpp_archive.py
- FOUND commits: 798b06c, 4e6d582
- Acceptance greps: can_view_site_admin 1, admin.router 1, Jabber server unavailable 2, removeprefix 1, strpos 1, :vhost 2, response_model=FederationTraffic 1, def traffic_by_domain 1

---
*Phase: 10-federation-load-test-admin-screens-and-bridge*
*Completed: 2026-11-30*
