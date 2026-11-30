---
phase: 02-realtime-room-chat
plan: 17
subsystem: api
tags: [fastapi, websocket, hub, pydantic, sqlalchemy, postgres]

requires:
  - phase: 02-realtime-room-chat
    provides: "/ws handshake, hub with per-socket bounded queues, Chat/ChatMember/Message models (plan 02)"
provides:
  - "POST /api/v1/chats/{chat_id}/messages: commit then publish message.created"
  - "MessageCreated event union and Hub.publish / run_after_commit"
  - "can_read_chat and can_post policy functions"
affects: [02-03, 02-05, 02-18, realtime, messages, frontend]

actuals:
  tokens: 5560
  tasks: 3
  commits: 4
plan_head_before: c2f4a5ac7ac87c37c837f513e3b9fee7c858b436
plan_head_after: eabdc1e1ac183ebb7201e3d1805321df82926b05

tech-stack:
  added: []
  patterns:
    - "Commit, then publish via run_after_commit; a post-commit failure is logged, never raised"
    - "Per-chat seq from one UPDATE ... RETURNING statement; the row lock serialises sends"
    - "Event envelope: {type, <resource>} with a discriminated ServerEvent union"

key-files:
  created:
    - backend/app/schemas/message.py
    - backend/app/schemas/events.py
    - backend/app/repositories/chat.py
    - backend/app/repositories/message.py
    - backend/app/services/message.py
    - backend/app/api/v1/endpoints/messages.py
    - backend/tests/test_api/test_messages.py
    - backend/tests/test_policy.py
  modified:
    - backend/app/schemas/user.py
    - backend/app/repositories/chat_member.py
    - backend/app/policy.py
    - backend/app/realtime/hub.py
    - backend/app/api/v1/api.py
    - backend/tests/test_realtime/test_ws.py

key-decisions:
  - "can_post delegates to can_read_chat for rooms; Phase 7 adds the dialog branch"
  - "publish and run_after_commit live with the event union they serialise"

requirements-completed: [MSG-01, MSG-06, MSG-09]

duration: 4min
completed: 2026-11-28
status: complete

coverage:
  - id: D1
    description: "A member's POST is committed and reaches another member's open WebSocket as message.created"
    requirement: MSG-09
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_ws.py#test_posted_message_is_committed_and_reaches_another_members_socket"
        status: pass
    human_judgment: false
  - id: D2
    description: "message.created is published only after the commit"
    requirement: MSG-09
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_ws.py#test_message_event_is_published_only_after_the_commit"
        status: pass
    human_judgment: false
  - id: D3
    description: "Blank, NUL, over-3072-byte, unknown-chat, non-member, unauthenticated and duplicate sends are refused with the specified codes and texts"
    requirement: MSG-01
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py"
        status: pass
    human_judgment: false
  - id: D4
    description: "Message text is stored and published exactly as sent (emoji and line breaks kept)"
    requirement: MSG-06
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_text_is_stored_exactly_as_sent"
        status: pass
    human_judgment: false
---

# Phase 2 Plan 17: Message send and message.created publish Summary

**REST message send that commits, then publishes a typed message.created event through the hub to every socket subscribed to the chat, with UTF-8 byte-limit, NUL, blank, membership and duplicate refusals.**

## Performance

- **Duration:** 4 min
- **Tasks:** 3
- **Files modified:** 14

## Accomplishments

- Event envelope and `Hub.publish`: serialised once, put on each subscriber's bounded queue, a full queue closes the socket with 1013, nothing awaits a socket.
- `run_after_commit` logs a post-commit failure as a warning and returns.
- Tracer proven: alice's POST answers 201 and bob's open socket receives `message.created` equal to the 201 body (seq 1, author {id, username}).
- Send refusals covered: 3,072 bytes of emoji accepted, 3,073 refused with "Message is too long (max 3 KB)"; blank, NUL, missing client_msg_id 422; 404, 403, 401; duplicate (chat, author, client_msg_id) 409 with one row; DB CHECK backstop.

## Task Commits

1. **Task 1: message.created event and hub publish** - `a23da21` (test, RED), `5f6cc2a` (feat, GREEN)
2. **Task 2: tracer, POST to socket** - `f7defd3` (feat)
3. **Task 3: send refusals and policy decisions** - `eabdc1e` (test)

**Plan metadata:** docs commit follows this summary.

## TDD Gate Compliance

- RED (`a23da21`): `hub.publish` and `run_after_commit` did not exist; both new tests failed with AttributeError. `gsd_run check tdd-red-evidence` on the pytest JUnit XML returned RED_EVIDENCE_OK (reason target_test_failed). Semantic assessment: the target test executed and failed because the planned hub method was missing, not on setup or import.
- GREEN (`5f6cc2a`): all 4 tests in test_ws.py pass.

## K020 mutation proofs

| Mutation | Test turned red |
|----------|-----------------|
| `run_after_commit` re-raises | `test_run_after_commit_logs_a_failing_step_instead_of_raising` |
| publish to every registered connection instead of the topic's subscribers | `test_published_event_reaches_only_the_sockets_subscribed_to_its_topic` (alice's first frame was seq 1) |
| publish moved above `db.commit()` | `test_message_event_is_published_only_after_the_commit` |
| publish deleted | `test_posted_message_is_committed_and_reaches_another_members_socket` (timeout) and the order test |
| 3 KB byte check dropped from the schema | `test_3073_bytes_are_refused` (DB CHECK raises IntegrityError) |
| `uq_messages_client_msg` mapping removed | `test_repeated_client_msg_id_answers_409_with_one_row` |
| `can_post` returns True | `test_non_member_answers_403` and `test_non_member_cannot_read_or_post` |

## Decisions Made

- `can_post` delegates to `can_read_chat`; Phase 7 adds the dialog branch.
- `publish` and `run_after_commit` landed with the event union they serialise.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical] Added an order test for commit-then-publish**
- **Found during:** Task 2
- **Issue:** The plan's mutation (publish above `db.commit()`) left the tracer test green, because the socket still receives the frame; the prohibition "event published only after the commit succeeds" was unproven.
- **Fix:** Added `test_message_event_is_published_only_after_the_commit`, which records the call order of `db.commit` and `hub.publish`.
- **Files modified:** backend/tests/test_realtime/test_ws.py
- **Commit:** f7defd3

---

**Total deviations:** 1 auto-fixed (1 missing critical)
**Impact on plan:** Test-only addition; makes the stated K020 proof true.

## Issues Encountered

None.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Plan 03 can widen `ServerEvent` to a union and extend the hub; plan 18 builds history on the stored `seq`.
- Full backend suite: 154 passed; ruff and mypy clean.

## Self-Check: PASSED

All created files exist; commits a23da21, 5f6cc2a, f7defd3, eabdc1e are ancestors of HEAD.
