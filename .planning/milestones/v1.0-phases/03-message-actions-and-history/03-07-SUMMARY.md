---
phase: 03-message-actions-and-history
plan: 07
subsystem: testing
tags: [websocket, nginx, explain, postgres, smoke]
requires:
  - phase: 03-message-actions-and-history
    provides: reply, edit, delete routes, typing relay and the get_loaded and get_for_update repository methods (plans 01, 02, 04, 05)
provides:
  - ws_smoke steps for reply quote, edit, typing and delete through nginx
  - explain_plans coverage of the reply join, single-message loader and row lock at 10,500 messages
affects: [03-08, 03-09, 03-10, 03-11]
actuals:
  tokens: 6000
  tasks: 2
  commits: 2
plan_head_before: ac0dc7e3b1258fad2a2a9b158e4a342181c6352c
plan_head_after: 09a5e8a64b1fe957c01589145776899bdde9f3cd
tech-stack:
  added: []
  patterns: [next_event task created before each REST call, seed deletes in a statement separate from the insert]
key-files:
  created: []
  modified:
    - scripts/ws_smoke.py
    - scripts/explain_plans.py
key-decisions:
  - "Reused the existing script helpers; no new helper added"
requirements-completed: [MSG-03, MSG-04, MSG-05, MSG-07, MSG-11]
coverage:
  - id: D1
    description: "Through nginx, a reply's message.created carries the original's snippet, an edit arrives as message.updated with edited_at, typing arrives as typing.started with the username, and a delete arrives as message.deleted with the message ref; history then shows the reply with reply_to null and reply_to_seq kept"
    requirement: MSG-04
    verification:
      - kind: integration
        ref: "cat scripts/ws_smoke.py | docker compose exec -T backend python -I - (WS SMOKE OK)"
        status: pass
    human_judgment: false
  - id: D2
    description: "History pages, the single-message loader and the row lock use index scans with no Seq Scan, no hash spill and Batches 1 or less on 10,500 messages with replies and deleted originals; the compose messages count is unchanged"
    requirement: MSG-07
    verification:
      - kind: integration
        ref: "cat scripts/explain_plans.py | docker compose exec -T backend python - (EXPLAIN OK, messages count 12 before and after)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Scrolling up a seeded 10,500-message room loads older pages without the view jumping, replies show quotes, and 'Beginning of #long-history' appears at the top"
    requirement: MSG-07
    verification: []
    human_judgment: true
    rationale: "Scroll feel, jump-free prepend and responsiveness have no automated measurement; the plan assigns this to the end-of-phase human check"
duration: 2 min
completed: 2026-11-28
status: complete
---

# Phase 3 Plan 07: Reply, edit, typing, delete smoke and reply-join plan check Summary

**ws_smoke now proves reply quote, edit, typing and delete reach another member through nginx (edit latency 0.022 s), and explain_plans proves the reply join, get_loaded and get_for_update stay on index scans at 10,500 messages.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-28T02:50:29Z
- **Completed:** 2026-11-28T02:52:30Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- `ws_smoke.py`: A1 replies with `reply_to_seq`, B's `message.created` carries `reply_to.snippet == "smoke 👋"`; A1's PATCH returns `edited_at` and B gets `message.updated` in 0.022 s; B's typing frame reaches A2 as `typing.started` with B's username; A1's DELETE reaches B as `message.deleted` with `{chat_id, seq, author_id}`; history shows the reply with `reply_to` null and `reply_to_seq` kept. Run prints WS SMOKE OK.
- `explain_plans.py`: seed gives every tenth message a `reply_to_seq` of `n - 25`, then deletes every 500th message in a separate statement (K023), so some quotes resolve to a missing row. `get_loaded` and `get_for_update` plans added. Run prints EXPLAIN OK; messages count 12 before and after (rollback holds).

## Plan scan nodes (10,500 messages, actual time)

| Query | Scan on `messages` | Scan on `messages_1` (reply join) | Execution time |
|-------|---------------------|-------------------------------------|----------------|
| newest page | Index Scan Backward uq_messages_chat_seq | Index Scan uq_messages_chat_seq | 0.142 ms |
| before_seq 120 | Index Scan Backward uq_messages_chat_seq | Index Scan uq_messages_chat_seq | 0.097 ms |
| after_seq 10400 | Index Scan uq_messages_chat_seq | Index Scan uq_messages_chat_seq | 0.095 ms |
| get_loaded (seq 10490) | Index Scan uq_messages_chat_seq | Index Scan uq_messages_chat_seq | 0.045 ms |
| get_for_update (seq 10490) | LockRows over Index Scan uq_messages_chat_seq | none | 0.014 ms |

No Seq Scan on messages or chat_members, no Hash batches above 1, no temp written.

## Task Commits

1. **Task 1: Reply, edit, typing and delete reach another member through nginx** - `105117d` (test)
2. **Task 2: Query plans with the reply join on 10,500 messages** - `09a5e8a` (test)

## Files Created/Modified
- `scripts/ws_smoke.py` - reply, edit, typing and delete steps inside the two-socket block
- `scripts/explain_plans.py` - reply seed, deleted originals, `get_loaded` and `get_for_update` calls

## Decisions Made
None - followed plan as specified.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. `ruff check` reports I001 (import order) on `scripts/explain_plans.py` when run on the file alone; the import block is untouched by this plan and was already in that state.

## Pending Human Check

Task 2's `<human-check>` (seed a `long-history` room with 10,500 messages by SQL and scroll it to "Beginning of #long-history") is deferred to the end-of-phase verification under `human_verify_mode: end-of-phase`. It covers SC3's scroll feel and is not yet performed.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Server side of SC1, SC2, SC5 proven through nginx; SC3's query side clean at 10,500 rows.
- The `long-history` seed command is in 03-07-PLAN.md Task 2 for whoever runs the manual scroll check.

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*

## Self-Check: PASSED
