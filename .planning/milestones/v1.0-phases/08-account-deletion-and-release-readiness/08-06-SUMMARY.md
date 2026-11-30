---
phase: 08-account-deletion-and-release-readiness
plan: 06
subsystem: database
tags: [seed, demo-data, postgres, explain, k029, fastapi, sqlalchemy]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: "auth_service.create_user with the username registry (08-03), owned_summary and the deletion flow (08-01)"
provides:
  - "python -m app.seed: five demo logins, public room general with 10,500 messages, bob's pending request to alice, one transaction"
  - "MessageRepository.insert_demo_series, ChatRepository.set_last_seq, RoomRepository.get_by_name"
  - "scripts/explain_plans.py checks owned_summary, every FK into users and chats, and the DELETE FROM users trigger times"
affects: [08-07, 08-09, 08-10, release-readiness, readme]

actuals:
  tokens: 3675
  tasks: 3
  commits: 5

plan_head_before: 511c942a819fd5c4c3a9b3a877651e3794c770f4
plan_head_after: 5e9b6ea277444f0712fdd45d3f91c26e00724d29

tech-stack:
  added: []
  patterns:
    - "Seed goes through the production write steps; only the bulk message series is raw SQL"
    - "Conflicts are detected by the database constraints (registry primary key, unique email) and mapped to a named exit 1"

key-files:
  created:
    - backend/app/seed.py
    - backend/tests/test_seed.py
  modified:
    - backend/app/repositories/message.py
    - backend/app/repositories/chat.py
    - backend/app/repositories/room.py
    - scripts/explain_plans.py

key-decisions:
  - "owned_summary counts members with a correlated scalar subquery so the plan check has no hot-room estimate at a join input"
  - "The DELETE FROM users plan is explained last in the rolled-back transaction, because it removes the probe user the other captured statements still need"

patterns-established:
  - "Plan check on demo data runs in the throwaway compose project chat-explain and is removed with down -v"

requirements-completed: [DEPL-05]

duration: 7min
completed: 2026-11-29
status: complete
---

# Phase 8 Plan 06: Demo seed and K029 plan check Summary

**One command, `docker compose exec backend python -m app.seed`, loads alice, bob, carol, dave and eve (demo-pass), the public room general with 10,500 messages over 12 months and bob's pending friend request; a rerun is a no-op and any conflicting data rolls the run back naming it.**

## Performance

- **Duration:** 7 min
- **Started:** 2026-11-29T09:22:37Z
- **Completed:** 2026-11-29T09:29:50Z
- **Tasks:** 3
- **Files modified:** 6

## Accomplishments

- `app.seed` creates users through `AuthService.create_user`, the room and memberships through `RoomService.create_write_step` and `join_write_step`, the request through `FriendRequestService.send_write_step`, and bulk-inserts only the messages (one `INSERT ... SELECT generate_series`), all in one transaction. Nothing in startup or compose runs it and no environment flag exists.
- After the seed `chats.last_seq` is 10,500, every read cursor is 10,500, alice's unread count is 0 and her next post gets seq 10,501 (mutation check: dropping `set_last_seq` fails the test).
- Rerun prints "Demo data already present" and the logins, exit 0, writes nothing. A taken or retired username, a taken email or a foreign `general` room logs "Demo data conflict: ..." and exits 1 with nothing written.
- Real stack check in the throwaway project: first run created the data, second run reported it present, both exit 0.
- K029 plan check passed (`EXPLAIN OK`, both workloads) on demo-sized data, including the new owned-rooms summary, the FK index check (0 missing) and the DELETE trigger times.

## K029 plan check record

Run in compose project `chat-explain` (`WEB_PORT=18081 docker compose -p chat-explain up -d --build --wait`, seed, script via stdin, `down -v`). `docker compose -p chat-explain ps -q` printed nothing afterwards and no `chat-explain` volume remains.

History, newest page and before_seq 120 (concentrated and mixed), keyset on `uq_messages_chat_seq`, no Seq Scan, all join inputs within 10x:

```
Limit (estimated rows=51 actual rows=51.0 loops=1)
  Index Scan using uq_messages_chat_seq on messages (estimated rows=10479 actual rows=51.0 loops=1)
  (lateral probes: users_pkey, uq_messages_chat_seq, uq_attachments_message, each rows=1 per loop)
```

Members of the 1,000-member room (concentrated): hash of the room's rows, one batch, estimates match.

```
Hash Join (estimated rows=972 actual rows=1033.0 loops=1)
  Seq Scan on users (estimated rows=5005 actual rows=5005.0 loops=1)
  Hash (estimated rows=972 actual rows=1033.0 loops=1 batches=1)
    Bitmap Index Scan using pk_chat_members (estimated rows=972 actual rows=1034.0 loops=1)
```

Owned-rooms summary of the big room's owner (both workloads):

```
Index Scan using ix_rooms_owner_id on rooms (estimated rows=1 actual rows=1.0 loops=1)
  Aggregate (estimated rows=1 actual rows=1.0 loops=1)
    Index Only Scan using uq_chat_members_chat_user_role on chat_members (estimated rows=9 actual rows=1033.0 loops=1)
```

FK index check: 0 foreign keys into `users` and `chats` without a leading-column index in both workloads. Falsifiability: dropping `ix_messages_author_id` inside a rolled-back transaction makes the same catalog query list `messages.author_id (messages_author_id_fkey)`.

`DELETE FROM users` of a user with 1,050 authored messages, 1,050 uploaded attachments, 109 memberships, dialogs, bans and invitations (concentrated run, Execution Time 45.4 ms; mixed 46.4 ms). Slowest constraint triggers, in ms:

| Trigger | concentrated | mixed |
|---------|--------------|-------|
| attachments_uploader_id_fkey (users) | 11.841 | 11.281 |
| messages_author_id_fkey (users) | 10.482 | 10.305 |
| fk_attachments_message (attachments, 1050 calls) | 7.151 | 8.211 |
| messages_chat_id_fkey (messages, 1050 calls) | 6.671 | 6.644 |
| attachments_chat_id_fkey (attachments, 1050 calls) | 6.480 | 7.293 |
| fk_rooms_owner_admin (chat_members, 109 calls) | 1.504 | 1.458 |
| every other trigger | under 0.25 | under 0.25 |

## Task Commits

1. **Task 1: seed creates users, #general, messages, request** - `b208543` (test, RED), `aee3214` (feat, GREEN)
2. **Task 2: rerun and conflicts** - `a859d4c` (test, RED), `062c59f` (feat, GREEN)
3. **Task 3: K029 plan check on demo data** - `5e9b6ea` (feat)

## Files Created/Modified

- `backend/app/seed.py` - `seed(db)`, `main()`, constants; `python -m app.seed` entry point
- `backend/app/repositories/message.py` - `insert_demo_series`, one bound INSERT ... SELECT generate_series with DB-side timestamps
- `backend/app/repositories/chat.py` - `set_last_seq`
- `backend/app/repositories/room.py` - `get_by_name` (owner loaded); `owned_summary` member count is now a correlated subquery
- `backend/tests/test_seed.py` - 11 tests: content, timestamps, cursors and next seq, request, log lines, rerun, four conflicts
- `scripts/explain_plans.py` - usernames registry rows (D-11 retire), `owned_summary` capture, FK index check, DELETE FROM users plan

## Decisions Made

- #general description: "Demo room with a year of history" (plan discretion).
- Seed holds no `select()`: the presence check is `room_repository.get_by_name`; user conflicts come from `create_user`'s constraint mapping, so retired names need no extra query.
- Only the create-room after-commit step runs after the seed commit; hub events from the seed process reach no socket.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] owned_summary tripped the K029 rule table**
- **Found during:** Task 3 (first run of the extended script)
- **Issue:** The joined-and-grouped form planned a Nested Loop whose inner Index Only Scan on `chat_members` estimated 9 rows against 1,033 actual (planner uses the per-chat average for a parameterised inner scan), which the rule table treats as a block.
- **Fix:** Member count is now a correlated scalar subquery (`select(func.count()).where(ChatMember.chat_id == Room.chat_id).scalar_subquery()`). Same index-only scan per room; the misestimate is no longer at a join input. Shape and consumers (`OwnedRoom`, `user_service.owned_rooms`) are unchanged; the 53 related account-deletion, user and room tests pass.
- **Files modified:** backend/app/repositories/room.py (already in the plan's file list)
- **Committed in:** 5e9b6ea

**2. [Rule 3 - Blocking] DELETE plan placed after the captured plans**
- **Found during:** Task 3
- **Issue:** Running `EXPLAIN ANALYZE DELETE FROM users` of the probe user before the captured statements broke the later invitation insert (FK to the now-deleted user).
- **Fix:** The delete is explained last, still inside the rolled-back transaction.
- **Files modified:** scripts/explain_plans.py
- **Committed in:** 5e9b6ea

---

**Total deviations:** 2 auto-fixed (2 blocking)
**Impact on plan:** Both needed to get a passing, meaningful plan check; no scope change.

## Issues Encountered

- RED for Task 1 needed an importable module, so the RED commit carries a one-line stub `seed` that does nothing; the six tests failed on their assertions against it.
- The Nested Loop estimate above is still 9 versus 1,033 inside the owned-rooms Aggregate. It is a hot-room average-versus-actual effect with no alternative plan (one outer row, index-only scan is optimal), recorded here rather than hidden.
- Not covered: two seed runs at once (explicit plan assumption, constraints serialise them).

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- The README plan can document `docker compose exec backend python -m app.seed` and label the five logins demo-only (T-08-20).
- The full backend suite passes (895 tests), ruff and mypy are clean.

## Self-Check: PASSED

- backend/app/seed.py, backend/tests/test_seed.py: found
- Commits b208543, aee3214, a859d4c, 062c59f, 5e9b6ea: reachable from HEAD
- Acceptance greps: `async def seed` 1, `create_user` 1, `generate_series` 1, `def set_last_seq` 1, `Demo data already present` 1, `Demo data conflict` 2, `SystemExit(1)` 2, `INSERT INTO usernames` 1, `owned_summary` 1, `pg_constraint` 1; no `app.seed` in main.py, lifespan.py or docker-compose.yml
