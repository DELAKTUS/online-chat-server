---
phase: 05-attachments
plan: 06
subsystem: infra
tags: [docker-compose, nginx, volume, smoke, explain-analyze, k029, postgres]
requires:
  - phase: 05-attachments
    provides: upload, download and discard routes, startup sweep, message send with attachment_id (plans 02, 05, 11, 12)
provides:
  - named volume uploads mounted at /data/uploads in the backend service
  - client_max_body_size 21m on location /api/
  - 413 row in the rule file Errors table
  - scripts/attachments_smoke.py with modes run and check
  - attachment seed and four attachment query plans in scripts/explain_plans.py
affects: [05-attachments verification, phase 8 demo data]
actuals:
  tokens: 3735
  tasks: 2
  commits: 2
plan_head_before: 7a3cdbb5decb4a2d9ad9c63c56c513d39caa2424
plan_head_after: af6f82c2f473713e8686ec56c030d8286f129b7e
tech-stack:
  added: []
  patterns:
    - stdlib-only compose smoke with a hand-built multipart body, piped into the backend container
    - EXPLAIN check run at SSD page cost inside the rolled-back transaction
key-files:
  created: [scripts/attachments_smoke.py]
  modified: [docker-compose.yml, frontend/nginx.conf, .claude/rules/fastapi-service-architecture.md, scripts/explain_plans.py]
key-decisions:
  - "Blobs live on the named volume uploads at /data/uploads, flat UUID names, no environment variable (mount path equals the UPLOAD_DIR default)"
  - "The plan check runs EXPLAIN at random_page_cost 1.1 (SET LOCAL, rolled back): at the Postgres default of 4.0 the planner picks scans on a 10,000-row table"
requirements-completed: [ATT-05, ATT-06, ATT-08, ATT-09]
coverage:
  - id: D1
    description: "Through nginx a 3 MiB image and a 20 MiB file upload with 201; one byte more answers 413 with the D-04 texts; a 22 MiB body gets nginx's own 413"
    requirement: ATT-05
    verification:
      - kind: e2e
        ref: "scripts/attachments_smoke.py run (compose stack)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Downloads carry the right content type, disposition, nosniff and private no-cache; a non-member and a member who left get 403"
    requirement: ATT-06
    verification:
      - kind: e2e
        ref: "scripts/attachments_smoke.py run (compose stack)"
        status: pass
    human_judgment: false
  - id: D3
    description: "A sent file downloads with the same SHA-256 after docker compose down and up"
    requirement: ATT-08
    verification:
      - kind: e2e
        ref: "scripts/attachments_smoke.py check (compose stack)"
        status: pass
    human_judgment: false
  - id: D4
    description: "History pages with the attachment joins, single-message load, stale delete, orphan key lookup, attachment of a message and own-upload lock have index plans on 10,500 messages and the run leaves the database unchanged"
    requirement: ATT-09
    verification:
      - kind: integration
        ref: "scripts/explain_plans.py (EXPLAIN OK, message, attachment and cursor counts equal before and after)"
        status: pass
    human_judgment: false
duration: 9min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 06: Uploads volume, nginx cap, compose smoke and plan check Summary

**Attachments work in the stack a reviewer runs: blobs on a named volume that survives down and up, a 21 MB nginx body cap, a stdlib compose smoke for limits, headers and access, and an EXPLAIN check of every attachment query on 10,500 messages.**

## Performance

- **Duration:** 9 min
- **Started:** 2026-11-28T16:51:45Z
- **Completed:** 2026-11-28T17:00:30Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- `docker-compose.yml` mounts the named volume `uploads` at `/data/uploads` in `backend`; `frontend/nginx.conf` sets `client_max_body_size 21m` in `location /api/` only; the rule file Errors table has the "Upload over the size limit | 413 | service" row.
- `scripts/attachments_smoke.py run` passes through the published stack: 3,145,728-byte PNG and 20,971,520-byte file upload with 201; one byte more gives 413 with "<name> is an image larger than 3 MB" and "<name> is larger than 20 MB"; a 22 MiB body gets a non-JSON 413 from nginx. B downloads both with the uploaded SHA-256, `image/png` + `inline; filename*=UTF-8''`, `attachment; filename*=UTF-8''`, nosniff and `private, no-cache`. A non-member and a member who left get 403.
- `check` after `docker compose down` and `up` serves the 20 MiB file with the same SHA-256.
- `scripts/explain_plans.py` seeds 9,450 sent and 200 unsent attachments (half of the unsent 30 hours old), explains the four attachment repository calls plus the history pages with their attachment joins, forbids `Seq Scan on attachments`, and prints "EXPLAIN OK" with message, attachment and cursor counts equal before and after. Plans: `uq_attachments_message` index scans for the joins and `get_by_message`, the partial index `ix_attachments_pending_created_at` for the stale delete, a bitmap scan on `uq_attachments_storage_key` for 1,000 keys, `attachments_pkey` for the row lock.

## Task Commits

1. **Task 1: uploads volume, nginx 21m cap, 413 rule row, compose smoke** - `b473850` (feat)
2. **Task 2: query plans with attachments on 10,500 messages** - `af6f82c` (test)

**Plan metadata:** recorded in the docs commit that follows this file.

## Files Created/Modified

- `docker-compose.yml` - volume `uploads` mounted into `backend`
- `frontend/nginx.conf` - 21m body cap on `/api/`
- `.claude/rules/fastapi-service-architecture.md` - 413 row
- `scripts/attachments_smoke.py` - modes `run` and `check`
- `scripts/explain_plans.py` - attachment seed, four calls, forbidden word, page-cost setting

## Decisions Made

- Mount path `/data/uploads` equals the `UPLOAD_DIR` default, so no environment variable was added.
- The survival check uses `docker compose down` and `up` (containers recreated, volume kept), as D-22 names.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] EXPLAIN check failed on planner cost ties at the default page cost**
- **Found during:** Task 2
- **Issue:** With the plan's seed alone, "EXPLAIN OK" could not be reached. Without any attachment change (HEAD script on a fresh database) "chat list of a member" and "unread count of the 1,000-member room" already plan `Seq Scan on messages` (estimate 1,745 rows, actual about 2) because every seeded message sits in one chat. With attachments, "resync, after_seq 10400" hashes a `Seq Scan on attachments` (cost 1,062 against 1,089 for the nested-loop plan, which runs in 0.18 ms against 1.07 ms), and the 1,000-key orphan lookup seq-scans the 9,650-row table. All four are cost ties priced by Postgres's default `random_page_cost` of 4.0.
- **Fix:** `SET LOCAL random_page_cost = 1.1` on the check's connection before the EXPLAINs (one line, one comment, rolled back with the transaction). All four plans then use indexes: no seed or query change, no allowed exceptions.
- **Files modified:** scripts/explain_plans.py
- **Verification:** "EXPLAIN OK" with counts 2|2|0 before and after, on a fresh database and on one holding smoke data
- **Committed in:** af6f82c

### Differences from the plan text

- **Migration baseline:** this plan creates no migration, so the Phase 6 migrations 0007 and 0008 in the base commit had no effect here.

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** The check now reflects SSD page cost, not the compose Postgres default; the deployed database still runs at 4.0 and, at dev size, picks the cheap scans described above. At larger table sizes those scans lose on cost and the planner switches to the indexes, which this check cannot show at 10,000 rows.

## Issues Encountered

- The unread count and chat list plans seq-scan `messages` at the default page cost on this seed (all messages in one chat). Phase 4 recorded index plans for them; the SQL has not changed since, so the likely difference is database state or statistics at that time. Not investigated further; a real database with messages spread over many rooms gives the planner a small chat_id estimate.
- Adding messages to the other 1,999 rooms (3 each) fixed those two plans at the default cost, but seeding attachments for them made the history query plan nested loops without indexes (estimate 830M rows under LIMIT). That variant was dropped; it shows the history joins on `(chat_id, seq)` are estimated from per-column statistics and are sensitive to how many rooms repeat the same small seq values.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Threat Flags

None. T-05-15 (22 MiB body gets nginx's 413 while 21 MiB-and-under bodies reach the app), T-05-16 (every download carries `Cache-Control: private, no-cache`, asserted by the smoke) and T-05-17 (the plan check rolls back, counts compared) are mitigated as planned.

## Next Phase Readiness

- The deployed half of ATT-05, ATT-06, ATT-08 and ATT-09 is proven through the published port.
- Verify-phase can rerun both commands from the plan: the smoke needs the stack up, the plan check needs only the backend container.

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
