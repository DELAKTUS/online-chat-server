---
phase: 02-realtime-room-chat
plan: 03
subsystem: realtime
tags: [fastapi, websocket, hub, nginx, uvicorn, pytest]

requires:
  - phase: 02-realtime-room-chat
    provides: "/ws handshake and hub with bounded per-socket queues (plan 02), publish and run_after_commit (plan 17)"
provides:
  - "Hub.subscribe_user, unsubscribe_user, close_session, close_user, revoke_membership"
  - "MemberLeft and MembershipRevoked events with id-only refs in the ServerEvent union"
  - "nginx location = /ws reaching the backend with the browser's host:port"
  - "uvicorn --ws-ping-interval 20 --ws-ping-timeout 20, one worker"
affects: [02-05, 02-06, 02-07, realtime, frontend]

actuals:
  tokens: 3684
  tasks: 2
  commits: 2
plan_head_before: a5b894617ea1f18740b41ecdb69e65979d9bd7cf
plan_head_after: 1c422af9c5b19d3f593d078f2774d842809f10fa

tech-stack:
  added: []
  patterns:
    - "Access removal: revocation to user:{id}, unsubscribe, then member.left to the chat, under the per-user lock"
    - "Hub.unsubscribe is the single place a connection leaves a topic; unregister reuses it"

key-files:
  created:
    - backend/tests/test_realtime/test_hub.py
  modified:
    - backend/app/realtime/hub.py
    - backend/app/schemas/events.py
    - backend/tests/test_realtime/test_ws.py
    - frontend/nginx.conf
    - docker-compose.yml

key-decisions:
  - "close_user added beside close_session: password reset ends every session of a user and Phase 8 account deletion closes every socket of a user"
  - "Hub.unsubscribe extracted because unsubscribe_user and unregister both need it (two call sites)"

requirements-completed: [MSG-09, MSG-10, ROOM-07, SESS-02]

duration: 5min
completed: 2026-11-28
status: complete

coverage:
  - id: D1
    description: "A full 256-frame queue closes the socket with 1013 exactly once; close is idempotent and tolerates an already-gone socket"
    requirement: MSG-09
    verification:
      - kind: unit
        ref: "backend/tests/test_realtime/test_hub.py#test_publish_to_a_full_queue_closes_the_connection_once_without_waiting"
        status: pass
      - kind: unit
        ref: "backend/tests/test_realtime/test_hub.py#test_close_twice_sends_one_close_frame"
        status: pass
      - kind: unit
        ref: "backend/tests/test_realtime/test_hub.py#test_close_on_an_already_gone_socket_raises_nothing"
        status: pass
    human_judgment: false
  - id: D2
    description: "subscribe_user, unsubscribe_user, close_session and close_user act on exactly the intended connections"
    requirement: SESS-02
    verification:
      - kind: unit
        ref: "backend/tests/test_realtime/test_hub.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "revoke_membership gives the leaver membership.revoked and no member.left, gives the others member.left, and drops the leaver from chat:{id}"
    requirement: ROOM-07
    verification:
      - kind: unit
        ref: "backend/tests/test_realtime/test_hub.py#test_revoke_membership_tells_the_leaver_and_the_rest_and_drops_the_topic"
        status: pass
    human_judgment: false
  - id: D4
    description: "Handshake refusals (foreign or missing Origin, no, unknown or expired cookie) happen before accept; host:port Origins are accepted"
    requirement: MSG-10
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_ws.py"
        status: pass
    human_judgment: false
  - id: D5
    description: "An early event reaches the socket after accept; a revocation during the handshake waits for the per-user lock and removes the subscription; binary and non-JSON client frames are ignored"
    requirement: MSG-09
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_ws.py"
        status: pass
    human_judgment: false
  - id: D6
    description: "A WebSocket upgrade to /ws through the published nginx port reaches the backend and is refused with 403 without Origin and cookie"
    verification:
      - kind: other
        ref: "curl -H 'Upgrade: websocket' http://localhost:8080/ws prints 403 after docker compose up -d --build --wait"
        status: pass
    human_judgment: false
---

# Phase 2 Plan 03: Hub operations, lost-access events and /ws through nginx Summary

**Hub revocation, subscription and close operations with member.left and membership.revoked events, tested slow-consumer and handshake guarantees, and nginx plus uvicorn settings that carry /ws to the browser.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-27T22:08:50Z
- **Completed:** 2026-11-27T22:13:00Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- Hub exposes the operations plans 05 to 07 call after commit; `revoke_membership` orders revocation, unsubscribe, member.left under the per-user lock
- `/ws` upgrade through nginx answers 403 (was 200 index.html), with `Host $http_host` so the Origin check holds for localhost, 127.0.0.1 or a LAN address
- 8 hub tests and 8 new handshake tests; full backend suite 171 passed, ruff and mypy clean

## Task Commits

1. **Task 1: Hub membership and session operations, lost-access events, slow-consumer policy under test** - `3afcfa1` (feat)
2. **Task 2: /ws through nginx with handshake guarantees tested** - `1c422af` (feat)

## Files Created/Modified
- `backend/app/realtime/hub.py` - subscribe_user, unsubscribe_user, unsubscribe, close_session, close_user, revoke_membership
- `backend/app/schemas/events.py` - MemberRef, MembershipRef, MemberLeft, MembershipRevoked and the widened union
- `backend/tests/test_realtime/test_hub.py` - hub unit tests against fake sockets
- `backend/tests/test_realtime/test_ws.py` - handshake refusals, D-44, Pitfall 2, ignored frames
- `frontend/nginx.conf` - `location = /ws`
- `docker-compose.yml` - uvicorn ping flags

## K020 mutation proofs

| Mutation | Result |
|----------|--------|
| `publish`: QueueFull branch no longer closes | hub test red |
| `close`: closing guard removed | hub test red |
| `send_close`: RuntimeError no longer caught | hub test red |
| `revoke_membership`: member.left published before unsubscribe | hub test red |
| ws handshake: per-user lock replaced by a private lock | Pitfall 2 test red |
| ws handshake: Origin compared with settings.PUBLIC_URL | origin and host:port tests red |
| ws handshake: accept before subscribe | D-44 test red |

The plan's "awaited put" mutation does not apply: `publish` is synchronous and cannot await, so the QueueFull mutation covers the non-blocking guarantee.

## Decisions Made
- `close_user` added beside `close_session` as the plan records.
- `Hub.unsubscribe` extracted (two call sites); `unregister` iterates a copy of `connection.topics` while calling it.

## Deviations from Plan

None - plan executed exactly as written. `ws.py` needed no change: every handshake test passed against the plan 02 code.

## Issues Encountered
None. A first draft of test_hub.py was rejected by the K025 guard for a `# type: ignore`; replaced with `typing.cast`.

## User Setup Required
None - no external service configuration required. The compose stack was left running after the nginx check.

## Next Phase Readiness
Plans 05 to 07 can call `subscribe_user`, `revoke_membership`, `close_session` and `close_user` after commit.

## Self-Check: PASSED

Created and modified files exist; commits `3afcfa1` and `1c422af` are in HEAD ancestry; all acceptance greps print 1; compose curl prints 403.
