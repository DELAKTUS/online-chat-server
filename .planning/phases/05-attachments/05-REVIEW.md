---
phase: 05-attachments
reviewed: 2026-11-28T19:40:00Z
depth: standard
files_reviewed: 8
files_reviewed_list:
  - backend/app/repositories/attachment.py
  - backend/app/repositories/chat_member.py
  - backend/app/repositories/message.py
  - backend/tests/test_repositories/test_attachment.py
  - backend/tests/test_repositories/test_chat_member.py
  - backend/tests/test_repositories/test_message.py
  - backend/tests/test_services/test_attachment.py
  - scripts/explain_plans.py
findings:
  critical: 0
  warning: 4
  info: 3
  total: 7
  necessity: 0
status: issues_found
---

# Phase 05: Code Review Report

**Reviewed:** 2026-11-28T19:40:00Z
**Depth:** standard
**Files Reviewed:** 8
**Status:** issues_found

## Summary

Repository changes are sound. `with_relations` in `message.py` limits the page before the lateral probes. Each probe is `LIMIT 1` on a unique key, so rows are never multiplied. Chat scoping is intact on every query, and the `NULL` author case is handled with `is_distinct_from`. `attachment.py` and `chat_member.py` have no functional diff in this range. The sweep runs once at startup before the lifespan yields, so the blob-versus-upload race I checked for cannot occur.

The defects are in verification: one unfalsifiable test assertion, and an EXPLAIN gate (`scripts/explain_plans.py`) that can miss or hide the problems it exists to catch (K029).

No `<structural_findings>` block was provided. Necessity assessment was not run: the review config named no necessity reference, and none of the findings is a necessity candidate.

## Warnings

### WR-02: EXPLAIN gate re-executes mutating statements, so the plans it reports are not those of the real call

**File:** `scripts/explain_plans.py:285,315,333`
**Issue:** Each repository call runs for real first. `delete_stale_pending` deletes the stale rows and `advance_read_cursor` moves the cursor. The captured SQL is then re-run under `EXPLAIN (ANALYZE ...)` in the same transaction. The DELETE now matches 0 rows and the UPDATE now fails `last_read_seq < target`. The reported actual rows and loops for those two statements describe an empty second run, not the 100 deleted rows or the advanced cursor. Estimated-versus-actual and temp-block checks on them prove nothing.
**Fix:** Run the EXPLAIN pass against a reseeded state for mutating statements. Seed and explain first, and only then execute the calls that mutate. Or explain mutating statements before calling them (EXPLAIN ANALYZE rolls back to a savepoint):
```python
async with connection.begin_nested() as sp:
    rows = await connection.exec_driver_sql("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + statement, parameters)
    await sp.rollback()
```
Do this per statement, and drop the pre-execution of the real calls for the DELETE and UPDATE.

### WR-03: `capped` heuristic hides row-estimate violations whenever the planner underestimates

**File:** `scripts/explain_plans.py:229`
**Issue:** `capped = Limit and Actual Rows >= Plan Rows` assumes `Plan Rows` equals the LIMIT value. When the planner estimates fewer rows than the limit, for example est 3 against a LIMIT of 51, `Plan Rows` is the estimate. Any plan that returns at least the estimate is then marked truncated. That is true for every underestimate, which is exactly the K029 failure. The 10x join-input check is skipped for the whole subtree beneath, so the gate passes on the misestimates it is meant to flag.
**Fix:** Detect truncation from the real limit, not from the estimate. Pass the known page size into `violations` (`PAGE + 1` for the history queries, 1 for the probes). Or treat a Limit as capped only when `Actual Rows` equals the limit value read from the statement or the call table.

### WR-04: `3 in parameters.values()` does not prove the page limit is bound

**File:** `backend/tests/test_repositories/test_message.py:114`
**Issue:** `parameters` also holds `chat_id` and the other bound values. `chat_id` comes from a Postgres identity sequence that is not rolled back, so it can be 3 in an early test run. The assertion passes even if the page LIMIT is dropped or changed, which breaks K020. The `statement.index("LIMIT") < statement.index("JOIN")` check partly covers this, but the parameter check adds false confidence.
**Fix:** Assert on the limit parameter explicitly. Use distinct sentinel values, or compare `sorted(rows)` / `len(page)` against a `limit` that cannot equal `chat_id`, for example `limit=2` with 4 live messages, which the test already does through `[4, 3, 1]`. Drop the `3 in parameters.values()` line. If the parameter is kept, assert `parameters["param_N"]` by key.

### WR-05: Orphan key lookup count is printed but never enforced

**File:** `scripts/explain_plans.py:331`
**Issue:** K029 rule 2 requires one query per page. The script prints `orphan key lookup: N statements for M keys` but never fails when `N != 1`. A per-key loop regression passes `EXPLAIN OK`.
**Fix:**
```python
if len(orphan) != 1:
    failed = True
    print(f"FAIL {workload} / orphan key lookup: {len(orphan)} statements for {len(keys)} keys")
```

## Info

### IN-01: Unscoped delete in test

**File:** `backend/tests/test_repositories/test_message.py:92`
**Issue:** `delete(MessageRow).where(MessageRow.seq == 2)` has no `chat_id` filter. It deletes seq 2 in every chat visible to the transaction. Any other committed rows in the shared test container get hit. The rest of the repo rule scopes by `chat_id`.
**Fix:** `.where(MessageRow.chat_id == chat_id, MessageRow.seq == 2)`.

### IN-02: Script runs on import

**File:** `scripts/explain_plans.py:356`
**Issue:** `asyncio.run(main())` is called at module level with no `if __name__ == "__main__":` guard. Importing the module, for example from a linter or test collector, runs the VACUUM FULL and seed against the configured DB.
**Fix:**
```python
if __name__ == "__main__":
    asyncio.run(main())
```

### IN-03: `VACUUM FULL` on touched tables of whatever DB the engine points at

**File:** `scripts/explain_plans.py:176`
**Issue:** `reset_dead_tuples` takes `ACCESS EXCLUSIVE` locks and rewrites `users`, `chats`, `messages` and the other touched tables. It does this before each workload on the configured engine. Against a populated dev database this blocks other sessions and rewrites real data. The seed rollback keeps the data safe, but the script does not check that the target is a scratch database.
**Fix:** Refuse to run unless the tables are empty, or the target DB name matches an explicit scratch name, before the VACUUM.

---

_Reviewed: 2026-11-28T19:40:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
