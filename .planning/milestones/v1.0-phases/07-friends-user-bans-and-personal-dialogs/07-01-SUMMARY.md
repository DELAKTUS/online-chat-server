---
phase: 07-friends-user-bans-and-personal-dialogs
plan: 01
subsystem: api
tags: [fastapi, sqlalchemy, postgres, alembic, websocket, friend-requests]

requires:
  - phase: 06-moderation-and-invitations
    provides: room invitation service pattern (write step, run_after_commit, user:{id} events)
provides:
  - friend_requests table (migration 0010) with one pending row per user pair
  - FriendRequest model, schemas, FriendRequestCreated and FriendRequestDeleted events
  - FriendRequestService.send_write_step, send, list_for_user, delete and publish_request_deleted
  - GET, POST /api/v1/friend-requests/ and DELETE /api/v1/friend-requests/{request_id}
affects: [07-02 pair lock and send refusals, 07-03 accept, 07-07 user ban, 08 seed]

actuals:
  tokens: 5352
  tasks: 3
  commits: 3
plan_head_before: b9b33cf8032aaf4219daefc4e7e5fb080ff4e941
plan_head_after: 616fdb89fb42aaa284023d108bf2235a1d22d118

tech-stack:
  added: []
  patterns:
    - "Generated least/greatest columns (Computed, persisted) give a canonical pair order for a unique constraint"
    - "Participant-scoped DELETE ... RETURNING as the IDOR guard and race-safe claim"

key-files:
  created:
    - backend/migrations/versions/0010_create_friend_requests.py
    - backend/app/models/friend_request.py
    - backend/app/schemas/friend_request.py
    - backend/app/repositories/friend_request.py
    - backend/app/services/friend_request.py
    - backend/app/api/v1/endpoints/friend_requests.py
    - backend/tests/test_api/test_friend_requests.py
    - backend/tests/test_schemas/test_friend_request.py
    - backend/tests/test_services/test_friend_request.py
  modified:
    - backend/app/models/models.py
    - backend/app/schemas/events.py
    - backend/app/api/v1/api.py
    - backend/tests/test_openapi.py

key-decisions:
  - "No created_at and no status on friend_requests: a row exists only while pending"
  - "A gone or foreign request answers 404 'This friend request no longer exists'"
  - "Self-request 422 is raised in the endpoint before the service, per the rule file"

patterns-established:
  - "send_write_step flushes and never commits, returns after-commit work (D-40)"

requirements-completed: [FRND-02, FRND-04]

coverage:
  - id: D1
    description: "Send a friend request by username with optional text; both users' sockets receive friend_request.created, both list it"
    requirement: FRND-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_a_request_reaches_both_users_sockets_and_nobody_elses"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_both_users_list_the_pending_request_and_a_stranger_sees_none"
        status: pass
    human_judgment: false
  - id: D2
    description: "Self, unknown user and duplicate sends are refused with 422, 404 and 409"
    requirement: FRND-02
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_sending_to_yourself_answers_422"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_a_second_request_in_the_same_direction_answers_409"
        status: pass
    human_judgment: false
  - id: D3
    description: "Request text is trimmed, bounded at 500 characters, blank stored as null, NUL refused"
    requirement: FRND-02
    verification:
      - kind: unit
        ref: "backend/tests/test_schemas/test_friend_request.py"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_text_over_500_characters_answers_422"
        status: pass
    human_judgment: false
  - id: D4
    description: "Recipient declines or sender cancels; both tabs drop the request live; strangers get 404; a failed publish never fails the 204"
    requirement: FRND-04
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_the_recipient_declines_and_both_sockets_hear_only_the_id"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_friend_requests.py#test_a_stranger_gets_404_and_the_request_stays"
        status: pass
    human_judgment: false
  - id: D5
    description: "send_write_step leaves the commit to its caller"
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_friend_request.py#test_send_write_step_leaves_the_commit_to_its_caller"
        status: pass
    human_judgment: false

duration: 3 min
completed: 2026-11-29
status: complete
---

# Phase 7 Plan 01: Friend Requests Tracer Summary

**Friend requests by username: table with generated pair columns, send with text rules, list, decline and cancel, live over user:{id} sockets**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T23:52:04Z
- **Completed:** 2026-11-28T23:55:26Z
- **Tasks:** 3
- **Files modified:** 13

## Accomplishments
- Alice sends bob a request by username (case-insensitive); the 201 body, the `friend_request.created` event on both users' sockets and the list all carry the same object
- Self (422), unknown name (404) and duplicate in one direction (409, via `uq_friend_requests_pair`) are refused; text is trimmed, capped at 500 code points, blank stored as null, NUL refused
- Decline and cancel share one DELETE; a participant-scoped `DELETE ... RETURNING` is both the IDOR guard and the race claim; `friend_request.deleted` carries the id only
- A hub failure after the commit logs "Post-commit step failed" and never fails the response (D-40)

## Task Commits

1. **Task 1: Tracer part 1, send and list** - `6693c20` (feat)
2. **Task 2: Request text rules** - `454e148` (feat)
3. **Task 3: Decline and cancel** - `616fdb8` (feat)

**Plan metadata:** committed with this SUMMARY (docs)

## Files Created/Modified
- `backend/migrations/versions/0010_create_friend_requests.py` - table, CHECK, pair UNIQUE, FK indexes
- `backend/app/models/friend_request.py` - model with Computed user_low and user_high
- `backend/app/schemas/friend_request.py` - create (text rules), ref, read schema
- `backend/app/schemas/events.py` - FriendRequestCreated and FriendRequestDeleted in ServerEvent
- `backend/app/repositories/friend_request.py` - list_for_user, delete_for_participant
- `backend/app/services/friend_request.py` - send_write_step, send, delete, list_for_user, publish_request_deleted
- `backend/app/api/v1/endpoints/friend_requests.py` - GET, POST, DELETE routes
- `backend/tests/test_api/test_friend_requests.py`, `test_schemas/test_friend_request.py`, `test_services/test_friend_request.py`, `test_openapi.py`

## Decisions Made
None beyond the plan's recorded decisions (routes, 404 text, no created_at, unpaged list).

## Deviations from Plan

### Notes

**1. Task 3 event, repository method and OpenAPI entry landed in Task 1's commit**
- The FriendRequestDeleted event, `delete_for_participant` and the test_openapi name were written while the events, repository and union were open in Task 1; Task 3's commit holds the service delete, the route and the tests.
- Impact: none; no behavior differs.

**2. Tasks 2 and 3 (tdd="true") were not committed as separate RED then GREEN commits**
- Implementation and tests were written together; falsifiability was proven by mutation instead (K020): removing the self-check, the commit-in-write-step, the run_after_commit wrapper, the duplicate message, the 500 limit, the NUL check, the blank-to-null return, the participant filter and the after-commit wrapper in delete each made a test fail, then each was restored.
- Impact: no RED commit in git history for these two tasks.

**Total deviations:** 2 process notes, 0 code fixes.

## Issues Encountered
None. Full backend suite: 704 passed; ruff and mypy clean; single alembic head.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 07-02 can add the pair lock and refusals on top of `send_write_step`; plan 07-03 adds accept (FRND-04 accept half) and calls `publish_request_deleted`.

## Threat Flags
None - the new routes, events and table are all covered by T-07-01 to T-07-05.

## Known Stubs
None.

## Self-Check: PASSED
- Created files exist on disk; commits 6693c20, 454e148, 616fdb8 are ancestors of HEAD.

---
*Phase: 07-friends-user-bans-and-personal-dialogs*
*Completed: 2026-11-29*
