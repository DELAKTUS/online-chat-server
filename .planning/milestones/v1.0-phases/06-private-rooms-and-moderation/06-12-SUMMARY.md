---
phase: 06-private-rooms-and-moderation
plan: 12
subsystem: testing
tags: [explain-analyze, postgres, websocket, nginx, smoke]
requires:
  - phase: 06-private-rooms-and-moderation
    provides: "ban, invitation and member repositories; ban, unban and delete routes; membership.revoked event"
provides:
  - "EXPLAIN plans for the ban list, ban count, invitation inbox, room member ids and room role on demo-sized data"
  - "lost-access smoke through nginx: ban, unban and room delete against an open WebSocket"
affects: [06-13]
actuals:
  tokens: 1161
  tasks: 2
  commits: 2
plan_head_before: 79f08b3
plan_head_after: 5cd91533539d17889a2e67245f52c0edb105a63d
tech-stack:
  added: []
  patterns:
    - "set-based INSERT ... SELECT seeds rolled back after EXPLAIN"
key-files:
  created: []
  modified:
    - scripts/explain_plans.py
    - scripts/ws_smoke.py
key-decisions:
  - "No query or index change needed: every new read passed the K029 plan table as written"
requirements-completed: [MOD-09, MOD-05, MOD-07, MOD-08, ROOM-08, ROOM-06]
coverage:
  - id: D1
    description: "K029 plans for the five Phase 6 reads, run rolled back"
    requirement: MOD-09
    verification:
      - kind: integration
        ref: "cat scripts/explain_plans.py | docker compose exec -T backend python - (EXPLAIN OK, table counts equal before and after)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Ban, unban and room delete reach an open socket within 3 s and direct requests are refused, through nginx"
    requirement: MOD-05
    verification:
      - kind: e2e
        ref: "cat scripts/ws_smoke.py | docker compose exec -T backend python -I - (WS SMOKE OK)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Two-browser click-through of the phase success criteria (Manage room dialog layout, live updates in both tabs)"
    verification: []
    human_judgment: true
    rationale: "Two real browsers, live sockets and dialog layout; tests use jsdom and the ASGI transport. Done at the end of the phase."
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 12: Phase-level evidence Summary

**K029 query plans for the new ban, invitation and member reads, and an nginx smoke proving ban, unban and room delete hit an open WebSocket in under 50 ms.**

## Performance

- **Duration:** 3 min
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- `scripts/explain_plans.py` seeds 300 bans for the 1,000-member room and 40 invitations for the probe user, explains five new reads, and leaves the database unchanged (counts of users, rooms, chats, members, messages, bans, invitations and the read-cursor sum equal before and after).
- `scripts/ws_smoke.py` gains a lost-access block: ban gives `membership.revoked` cause banned in 0.019 s, then history 403 and join 403 "You are banned from this room"; ban list shows B banned by A; unban 204 and rejoin 201; room delete gives cause deleted in 0.006 s and history 404.

## Plan tops (demo data: 5,000 users, 2,000 rooms, 1,000-member room)

| Read | Top node | Notes |
|------|----------|-------|
| ban list page | Limit over top-N heapsort over Nested Loop Left Join | Hash Right Join on users, Seq Scan on room_bans (313 rows) and users (5,025 rows, small); 0.65 ms, no spill |
| ban count | Aggregate over Seq Scan on room_bans | 300 of 313 rows match, so a seq scan is cheapest; 0.02 ms |
| pending invitations | Nested Loop Left Join | Seq Scan on room_invitations (40 rows), index scans on rooms and users; 0.1 ms |
| member ids | Bitmap Heap Scan on chat_members | Bitmap Index Scan on uq_chat_members_chat_user_role, 1,033 rows, 0.1 ms |
| room role | Nested Loop | Index Only Scan on uq_chat_members_chat_user_role by (chat_id, user_id), 0.02 ms |

## Task Commits

1. **Task 1: Query plans** - `6b7a7f0` (test)
2. **Task 2: Lost-access smoke** - `5cd9153` (test)

## Decisions Made
- No index or query change: no forbidden node, no hash with Batches above 1, no temp written, so `FORBIDDEN` stays as it was.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- `ruff format --check` flags `scripts/explain_plans.py` from the repo root; the differences are in lines that predate this plan (the file is formatted for the backend line length), so I left them.
- The ban list plan hashes the whole `users` table once per page (5,025 rows, 0.5 ms). At the 300-user target this is irrelevant and `users` is not a K029 large table; revisit only if bans per room grow far beyond the seed.

## Known Stubs

None.

## Threat Flags

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Plan 13 can rely on the compose build containing the whole phase.
- The two-browser human check in plan 12 task 2 is deferred to the end of the phase.

## Self-Check: PASSED

- scripts/explain_plans.py and scripts/ws_smoke.py exist; commits 6b7a7f0 and 5cd9153 are on the branch.
- Acceptance greps: list_for_invitee 1, list_by_room 1, user_ids( 1, cause=banned 1, "deleted" 1.
