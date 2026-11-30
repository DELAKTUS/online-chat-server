---
phase: 08-account-deletion-and-release-readiness
plan: 02
subsystem: testing
tags: [postgres, concurrency, race-tests, pg_stat_activity, fastapi, sqlalchemy]

requires:
  - phase: 06-rooms-moderation
    provides: room row lock in join_room, accept and _locked_target; owner FK fk_rooms_owner_admin
  - phase: 05-attachments
    provides: per-request policy check in open_download, upload blob sweep
provides:
  - race test package with committing fixtures (race_engine, wait_for_lock, hold_commit, make_user)
  - proofs for join vs ban, accept vs ban, demotion vs ban, owner as ban or demotion target, delete vs send, upload and join, send-with-attachment vs ban, ranged download after ban
  - send and upload answer 404 instead of 500 when the room is deleted while they wait
affects: [08-05 account deletion race pairs, release readiness]

actuals:
  tokens: 5000
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns:
    - "two-connection race test: actor A held at commit, pg_stat_activity wait_event_type = 'Lock' asserted for actor B, then A released"
    - "race fixtures commit on the testcontainers engine and TRUNCATE every metadata table afterwards"

key-files:
  created:
    - backend/tests/test_services/test_races/__init__.py
    - backend/tests/test_services/test_races/conftest.py
    - backend/tests/test_services/test_races/test_room_races.py
  modified:
    - backend/app/services/message.py
    - backend/app/services/attachment.py
    - backend/tests/test_api/test_attachment_access.py

key-decisions:
  - "Pair 4 ban half stays tests-only: send and ban share no row lock, the end state rests on the per-request policy check (D-27); no membership lock added to send or upload"
  - "Upload foreign-key violations map by SQLSTATE class (psycopg ForeignKeyViolation), not by constraint name"
  - "next_seq keeps its int contract; send maps its NoResultFound to 404"

patterns-established:
  - "wait_for_lock polls pg_stat_activity with a commit per poll, because the backend status snapshot is cached for the life of a transaction"

requirements-completed: [PERF-05]

duration: 5 min
completed: 2026-11-29
status: complete
plan_head_before: 85b53eb0950e794a8541d4dda86a7ab18b1a5645
plan_head_after: 2a924440b59217aa6045b4cce6287bc249c1e48f
commits: 2

coverage:
  - id: D1
    description: "A join racing a ban ends banned and not a member; the join answers 403"
    requirement: PERF-05
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_a_member_banned_while_rejoining_ends_banned_and_not_a_member"
        status: pass
    human_judgment: false
  - id: D2
    description: "An invitation accept racing a ban leaves no banned member and no 500"
    requirement: PERF-05
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_a_ban_waiting_on_an_invitation_accept_removes_and_bans_the_new_member"
        status: pass
    human_judgment: false
  - id: D3
    description: "A demoted admin's ban is refused; the owner stays the room's only owner and admin"
    requirement: PERF-05
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_a_ban_by_an_admin_demoted_meanwhile_is_refused_and_the_room_keeps_its_owner"
        status: pass
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_an_admin_made_by_the_owner_cannot_ban_or_demote_the_owner"
        status: pass
    human_judgment: false
  - id: D4
    description: "A send, an upload or a join waiting on a room delete answers 404, never 500, and leaves no rows or blob"
    requirement: PERF-05
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_a_send_waiting_on_a_room_delete_answers_404_and_leaves_nothing_behind"
        status: pass
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_an_upload_waiting_on_a_room_delete_answers_404_and_leaves_no_blob"
        status: pass
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_a_join_waiting_on_a_room_delete_answers_404"
        status: pass
    human_judgment: false
  - id: D5
    description: "After a ban commits the banned user's downloads, Range included, answer 403 while a member still downloads"
    requirement: PERF-05
    verification:
      - kind: integration
        ref: "backend/tests/test_services/test_races/test_room_races.py#test_a_ban_finishes_while_the_banned_senders_attachment_message_is_held_at_commit"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_attachment_access.py#test_a_banned_uploader_is_refused_a_ranged_download_while_a_member_gets_the_bytes"
        status: pass
    human_judgment: false
---

# Phase 8 Plan 02: Room Race Proofs Summary

**Deterministic two-connection race tests (real commits, pg_stat_activity lock wait) prove no banned member, one admin owner per room and no file reachable by a non-member, and send and upload that lose to a room delete now answer 404 instead of 500.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-29T08:57:40Z
- **Completed:** 2026-11-29T09:02:41Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- Race harness in `backend/tests/test_services/test_races/conftest.py`: `race_engine` (TRUNCATE of every metadata table with `lock_timeout` 5 s after each test), `wait_for_lock`, `hold_commit`, `make_user`.
- Nine race tests: pairs 1, 2, 3 (demotion vs ban, owner as ban or demotion target), pair 4 (send, upload and join vs room delete; send with attachment vs ban), each asserting actor B waits on a Lock before A is released, except the send-vs-ban test where no lock exists by design.
- `MessageService.send` maps `NoResultFound` from `next_seq` to 404 "Chat not found"; `AttachmentService.upload` maps a foreign-key violation to 404 "Chat not found", rolls back and removes its blob.
- HTTP check: a banned uploader's `Range: bytes=0-3` download answers 403, a member gets 206 with the four bytes.
- Pair 6 proof is the existing `tests/test_services/test_message.py::test_concurrent_sends_get_gapless_seqs` (20 concurrent real-commit sends), passing unchanged.

## Task Commits

1. **Task 1: race harness and pairs 1 to 3** - `6869bbf` (test)
2. **Task 2: send, upload and join vs room delete, send vs ban, ranged download** - `2a92444` (fix)

**Plan metadata:** recorded in the docs commit that follows this summary.

## K020 Mutation Proofs

| Pair | Mutation | Failing assertion |
|------|----------|-------------------|
| 1 join vs ban | `join_room` reads the room without `get_for_update` | join returns the Room instead of 403: bob ends banned and a member |
| 2, 3, owner target | `_locked_target` reads the room without `get_for_update` | `assert await wait_for_lock(pid)` is False in all four tests (B never waits) |
| owner target, ban | drop the admin clause from `policy.removal_refusal` | B raises `IntegrityError` (`fk_rooms_owner_admin`) instead of 403 |
| owner target, demote | drop the owner clause from `policy.demotion_refusal` | B raises `IntegrityError` (`fk_rooms_owner_admin`) instead of 403 |
| 4 send vs delete | replace the `NoResultFound` handler in `send` | B raises `NoResultFound`, not 404 |
| 4 upload vs delete | drop the 404 mapping in `upload` | B raises `IntegrityError` (`attachments_chat_id_fkey`), not 404 |
| 4 join vs delete | `join_room` without `get_for_update` | B raises `IntegrityError` (`chat_members_chat_id_fkey`), not 404 |
| 4 ban half, D-27 | `open_download` skips `policy.can_read_chat` | send-vs-ban test fails (banned bob's download does not raise 403); the Range test and three older download-access tests fail with 200 == 403 |

Every mutated file was restored from its original text; `git status` showed only the plan's own changes afterwards.

## Files Created/Modified

- `backend/tests/test_services/test_races/conftest.py` - committing race fixtures
- `backend/tests/test_services/test_races/test_room_races.py` - nine race tests, helpers `banned_members`, `rooms_without_admin_owner`
- `backend/app/services/message.py` - 404 when the chat vanished under `next_seq`
- `backend/app/services/attachment.py` - 404, rollback and blob unlink on a foreign-key violation
- `backend/tests/test_api/test_attachment_access.py` - ranged download after a ban

## Decisions Made

- The send-with-attachment vs ban test forces the overlap at commit and asserts B finishes within 3 s; it adds no lock to send or upload (user decision at plan check).
- `wait_for_lock` commits its polling connection after every read: `pg_stat_activity` is snapshotted per transaction, so a long-lived read transaction would never see the wait.
- An upload that commits before a delete waits leaves its blob unreferenced after the cascade; the Phase 5 startup sweep removes it. No attachment row remains, so the file invariant holds.

## Deviations from Plan

None - plan executed exactly as written.

The ranged download test uses `bytes=0-3` on the 4-byte fixture file and Starlette answers 206 with all four bytes, as the plan specifies.

## Issues Encountered

None.

## Known Stubs

None.

## Next Phase Readiness

- Plan 05 adds the account-deletion pairs (5 and 7) on the same `test_races` harness.
- Full backend suite: 842 passed; `ruff check`, `ruff format --check` and `mypy app` clean.

## Self-Check: PASSED

---
*Phase: 08-account-deletion-and-release-readiness*
*Completed: 2026-11-29*
