---
phase: 03-message-actions-and-history
plan: 02
subsystem: realtime
tags: [websocket, fastapi, pydantic, typing-indicator]
requires:
  - phase: 02-realtime-room-chat
    provides: hub, /ws endpoint, ServerEvent union, policy
provides:
  - typing.started server event relayed to the other members of a chat
  - ClientMessage union (typing) validated in the /ws receive loop
  - Hub.publish exclude_user_id, Hub.typing_relayed throttle map
  - ClientMessage published in OpenAPI beside ServerEvent
affects: [03-05 frontend typing indicator, schema.d.ts regeneration]
actuals:
  tokens: 3390
  tasks: 2
  commits: 3
plan_head_before: c801d1395d32d558c7f0b891a3264c6299e0ea1a
plan_head_after: 6e0b84b0a8996824ed93e25ec386905b4aadcbf0
tech-stack:
  added: []
  patterns:
    - second discriminated union of bare client message names beside ServerEvent
    - per-(user, chat) throttle kept on the hub, checked before any DB work
key-files:
  created:
    - backend/tests/test_realtime/test_typing.py
  modified:
    - backend/app/schemas/events.py
    - backend/app/realtime/hub.py
    - backend/app/realtime/ws.py
    - backend/app/core/config.py
    - backend/app/main.py
    - backend/tests/conftest.py
    - backend/tests/test_openapi.py
key-decisions:
  - "Event name typing.started with payload under typing; client frame typing with {chat_id}"
  - "Throttle map lives on the hub so fresh_hub resets it; keys are not pruned on disconnect"
requirements-completed:
  - MSG-11
coverage:
  - id: D1
    description: "Typing from a member's socket reaches other members of that chat and none of the sender's tabs"
    requirement: MSG-11
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_typing.py#test_typing_reaches_the_other_members_and_never_the_senders_tabs"
        status: pass
    human_judgment: false
  - id: D2
    description: "Typing frames are throttled per user and chat, dropped for a chat the sender cannot post in, and malformed frames are ignored"
    requirement: MSG-11
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_typing.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "OpenAPI publishes ClientMessage and TypingStarted"
    requirement: MSG-11
    verification:
      - kind: unit
        ref: "backend/tests/test_openapi.py"
        status: pass
    human_judgment: false
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 03 Plan 02: Typing relay Summary

**Server relays `typing.started` to the other members of a chat over /ws, throttled per user and chat, policy-checked, never stored, with the client-message union published in OpenAPI.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T02:31:48Z
- **Completed:** 2026-11-28T02:34:30Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- /ws receive loop parses client frames with `client_message_adapter` (chat_id bounded 1..2147483647), throttles by (user, chat), asks `policy.can_post` in a short `SessionLocal` unit of work, then publishes `typing.started` with the sender's own id and username from the handshake session.
- `Hub.publish(..., exclude_user_id=)` skips every socket of the sender; `Hub.typing_relayed` holds the throttle times and is cleared by `fresh_hub`.
- `TYPING_RELAY_INTERVAL_SECONDS` (2.0) is a Settings field.
- `ChatAPI.openapi` publishes `ClientMessage` and `ServerEvent` through one loop over the two adapters.
- Tests prove order-based negatives (no sleeps, no clock patching). Mutating the policy check, the throttle check or the exclusion each fails a test.

## Task Commits

1. **Task 1 RED:** `08a861b` (test)
2. **Task 1 GREEN:** `b8e07a9` (feat)
3. **Task 2:** `6e0b84b` (feat)

## Files Created/Modified
- `backend/app/schemas/events.py` - TypingSignal, TypingStarted, TypingTarget, Typing, ClientMessage, client_message_adapter
- `backend/app/realtime/hub.py` - exclude_user_id, typing_relayed
- `backend/app/realtime/ws.py` - receive loop relaying typing
- `backend/app/core/config.py` - TYPING_RELAY_INTERVAL_SECONDS
- `backend/app/main.py` - ClientMessage in OpenAPI
- `backend/tests/test_realtime/test_typing.py` - relay, no-echo, throttle, policy, malformed-frame tests
- `backend/tests/conftest.py`, `backend/tests/test_openapi.py`

## TDD Gate Compliance

RED: `test_typing_reaches_the_other_members_and_never_the_senders_tabs` failed with a recv TimeoutError (no relay existed), the planned assertion target. GREEN `b8e07a9` follows RED `08a861b`. Full backend suite: 284 passed, ruff and mypy clean.

## Decisions Made
- Throttle time is recorded before the policy query, so a denied frame also consumes the interval; a flood costs no queries.
- `main.py` uses the existing `server_event_adapter` and the new `client_message_adapter` instead of building TypeAdapters, which also satisfied mypy.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Known Stubs
None

## Threat Flags
None. T-03-04..T-03-07 mitigated as planned: identity from the session, policy check, throttle before DB, validated bounded chat_id.

## Next Phase Readiness
`frontend/src/api/schema.d.ts` is not regenerated here; plan 05 regenerates it with the reply fields of plan 01.

## Self-Check: PASSED

Files exist, commits `08a861b`, `b8e07a9`, `6e0b84b` are on HEAD ancestry, acceptance greps all >= 1.
