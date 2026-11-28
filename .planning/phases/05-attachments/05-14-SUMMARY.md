---
phase: 05-attachments
plan: 14
subsystem: database
tags: [postgres, explain, k029, sqlalchemy, lateral, fastapi]
requires:
  - phase: 05-attachments
    provides: attachment history, orphan sweep and unread reads from plans 05-05, 05-06 and 05-11
provides:
  - one-statement page-first message history that passes K029 at random_page_cost=4 in both workloads
  - deterministic default-cost EXPLAIN harness with a dead-tuple assertion
  - clean RED and GREEN default-cost evidence in 05-VALIDATION.md
affects: [05-verification, phase-6]
actuals:
  tokens: 5283
  tasks: 3
  commits: 9
plan_head_before: 77ed75eac628b419f4a6e11d18b81141cc9c8e6a
plan_head_after: 0c98c374a4617d8f16573e800391982a521b9456
tech-stack:
  added: []
  patterns:
    - "history keyset page selected in a subquery, relations loaded through LATERAL probes with contains_eager"
    - "EXPLAIN harness resets dead tuples (VACUUM FULL, VACUUM) and asserts n_dead_tup = 0 before each workload"
key-files:
  created: []
  modified:
    - backend/app/repositories/message.py
    - backend/tests/test_repositories/test_message.py
    - backend/tests/test_repositories/test_attachment.py
    - backend/tests/test_repositories/test_chat_member.py
    - backend/tests/test_services/test_attachment.py
    - scripts/explain_plans.py
    - .planning/phases/05-attachments/05-VALIDATION.md
key-decisions:
  - "Earlier default-cost failures came from dead tuples left by rolled-back seeds, not from query shape"
  - "Keep the history LATERAL change: the 77ed75e SQL fails K029 in the mixed workload, the new SQL passes both"
  - "Revert orphan-key batching and the unread ORDER BY: their old SQL passes both workloads on the clean harness"
requirements-completed: [ATT-08, ATT-09]
duration: 10min (continuation session, after Tasks 1 and 2 were committed)
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 14: Default-cost K029 gap closure Summary

**Message history selects its (chat_id, seq) keyset page before loading relations through LATERAL probes, and a deterministic VACUUM FULL plus dead-tuple-asserted EXPLAIN harness shows every attachment query passing K029 at Compose's random_page_cost=4 in both workloads.**

## Performance

- **Duration:** about 10 min in the continuation session (earlier tasks were done in a prior session)
- **Completed:** 2026-11-28
- **Tasks:** 3
- **Files modified:** 7 (6 tracked code, test and script files plus 05-VALIDATION.md)

## Accomplishments

- History (`get_page`, `get_loaded`) loads author, reply, reply author and both attachments for at most `limit + 1` keyset rows in one statement; the 77ed75e SQL scanned `messages` and `attachments` in the mixed workload at defaults.
- The harness now runs `VACUUM FULL` then `VACUUM` on the seven seeded tables, fails unless `n_dead_tup` is 0, and analyzes only those tables inside the rolled-back seed.
- Final run: `EXPLAIN OK` in 3 of 3 runs, 21 statements per workload, counts `66|6|0` before and after, 569 backend tests, ruff and mypy green.

## Clean verdicts per label

| SQL | concentrated | mixed |
|---|---|---|
| 77ed75e history newest, before_seq 120, resync after_seq 10400 | pass | RED: Seq Scan on messages and attachments (3 of 3 runs) |
| 77ed75e single message with its quote | pass | pass |
| 77ed75e orphan lookup (1 statement, 1,000 keys) | pass | pass |
| 77ed75e unread chat list and unread count | pass | pass |
| Shipped history, all four labels | pass | pass |
| Shipped orphan lookup and unread (equal to 77ed75e) | pass | pass |
| Batched lookup at 256, 128, 64 (comparison only) | pass | pass |

Determinism: 5 of 5 runs on the earlier head, 3 of 3 on the 77ed75e SQL and 3 of 3 final runs gave identical verdicts and plan shapes. Exact SQL, parameters and failing nodes are in 05-VALIDATION.md.

## Task Commits

1. **Task 1: default-cost history selects the keyset page first** - `e632ee6` (test and harness), `3b687f3` (fix)
2. **Task 2: bound orphan-key probes and keep unread index-driven** - `f91ec51` (test), `79d7893` (fix), then reverted by `e7e5394` and `eabe432` (refactor); `0c98c37` restores the trailing newlines
3. **Task 3: enforce and record the full default-cost K029 gate** - `46ea715` (deterministic harness), `83bf609` (docs, evidence)

## Files Created/Modified

- `backend/app/repositories/message.py` - page subquery plus LATERAL relation probes
- `backend/tests/test_repositories/test_message.py` - one-statement and LIMIT-inside-subquery regression, payload cases
- `backend/tests/test_repositories/test_attachment.py` - known/absent key regression
- `backend/tests/test_repositories/test_chat_member.py` - after-cursor own-message, NULL-author and gap regression
- `backend/tests/test_services/test_attachment.py` - stale delete commits before key lookup (D-11, D-25)
- `scripts/explain_plans.py` - two-workload default-cost harness, dead-tuple reset and assertion
- `.planning/phases/05-attachments/05-VALIDATION.md` - 05-14 task map and evidence

## Decisions Made

- The plan 05-06 and 05-14 default-cost failures traced to dead tuples. Autovacuum cleaned different tables between runs, so verdicts flipped with no code change (dirty runs of the unbatched lookup disagreed).
- Keep a change only if the clean old SQL fails a K029 gate and the new SQL passes both workloads. Only history met that rule.

## Deviations from Plan

### User-approved plan adjustments

**1. [Rule 4 - Decision] Harness fix and re-baseline (checkpoint "Fix harness, re-baseline")**
- **Found during:** Task 2 evidence review
- **Issue:** verdicts changed between runs with no code change; Task 2's evidence was not trustworthy
- **Fix:** harness runs VACUUM FULL on every touched table, asserts zero dead tuples, analyzes the seeded tables after seeding; all gates, seeds, probes and random_page_cost=4 unchanged; the 77ed75e SQL was re-measured from a scratch copy copied into the container, never committed and never stashed
- **Files modified:** scripts/explain_plans.py
- **Commit:** 46ea715

**2. [Rule 4 - Decision] Revert the Task 2 production changes**
- **Issue:** clean RED shows the old orphan lookup and old unread SQL passing both workloads, so by the approved keep-or-revert rule neither change is justified
- **Fix:** batching and its batch-count tests reverted; unread ORDER BY and its shape assertion reverted; behavior regressions and the service-order regression kept
- **Commits:** e7e5394, eabe432, 0c98c37

**3. [Rule 4 - Decision, earlier] LATERAL relation probes for history**
- **Issue:** the plain page subquery with joined loaders did not pass the gate; the user approved the LATERAL shape in the earlier checkpoint
- **Commit:** 3b687f3 (kept after the clean re-baseline)

**4. [Rule 3 - Blocking] Plain VACUUM after VACUUM FULL**
- **Issue:** VACUUM FULL leaves `n_dead_tup` stale (room_bans reported 39 after it), so the zero-dead-tuple assertion failed on a clean table
- **Fix:** run plain VACUUM afterwards, which resets the counter
- **Commit:** 46ea715

### Plan statements no longer applicable

- 4, 8 or 16 orphan statements per workload became 1, because the lookup is unbatched; the 256, 128 and 64 candidates passed on the clean harness and are recorded only for comparison.
- The Task 2 criteria about a selected fixed bound and its batch-count tests no longer apply.

**Total deviations:** 4 (3 user-approved Rule 4, 1 Rule 3). **Impact:** the shipped production change is smaller than planned, only `message.py`; K029 holds at defaults with no GUC, schema change, easier seed or waived scan.

## Issues Encountered

- `ruff format --check` flags `scripts/explain_plans.py` (the pre-existing join-estimate expression from Task 1). Scripts are outside the plan's ruff scope and the gate expression was left unchanged by request.
- A first revert dropped the trailing newline of two files (helper trimmed it); fixed in `0c98c37`.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- The K029 gap is closed. The three manual browser checks from 05-VERIFICATION.md stay pending for re-verification.

## Self-Check: PASSED

- Files present: scripts/explain_plans.py found; backend/app/repositories/message.py found; backend/tests/test_repositories/test_message.py found; .planning/phases/05-attachments/05-VALIDATION.md found
- Commits reachable from HEAD: e632ee6 found, 3b687f3 found, f91ec51 found, 79d7893 found, 46ea715 found, e7e5394 found, eabe432 found, 83bf609 found, 0c98c37 found

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
