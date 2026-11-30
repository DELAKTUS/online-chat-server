---
phase: 02-realtime-room-chat
plan: 02
subsystem: realtime
tags: [fastapi, websocket, sqlalchemy, alembic, postgres, asyncio]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: session cookie and session_service.resolve, users table, savepoint test fixtures
provides:
  - migration 0004 with chats, chat_members and messages and every named constraint and index
  - Chat, ChatMember and Message models
  - chat_member_repository.chat_ids_for_user and policy.readable_chat_ids
  - Hub with bounded per-socket queues, writer task, idempotent close and per-user locks
  - WebSocket /ws handshake (Origin and Host check, cookie session, server-chosen subscriptions before accept)
  - in-loop ASGI socket test driver (AsgiSocket, ws_connect) and bob, bob_client, hub-reset fixtures
affects: [02-17, 02-03, realtime, messaging]

actuals:
  tokens: 5000
  tasks: 2
  commits: 4
plan_head_before: bcd0cc7bb996c8f9ec2cd91387a6c4afa5e90428
plan_head_after: 26526cbdfa854faaf88097b158f5644ff39e501b
commits: 4

tech-stack:
  added: []
  patterns:
    - "Module-level hub singleton imported by services and tests"
    - "Socket tests drive the ASGI app in the session loop through AsgiSocket, not Starlette TestClient"
    - "Handshake holds hub.user_locks[user_id] across register and the membership read"

key-files:
  created:
    - backend/migrations/versions/0004_create_chats.py
    - backend/app/models/chat.py
    - backend/app/models/chat_member.py
    - backend/app/models/message.py
    - backend/app/repositories/chat_member.py
    - backend/app/policy.py
    - backend/app/realtime/__init__.py
    - backend/app/realtime/hub.py
    - backend/app/realtime/ws.py
    - backend/tests/test_realtime/__init__.py
    - backend/tests/test_realtime/test_ws.py
  modified:
    - backend/app/main.py
    - backend/app/models/models.py
    - backend/tests/conftest.py

key-decisions:
  - "hub is a module-level singleton, not created in lifespan: services, the Phase 8 seed and tests import it, and uvicorn already closes sockets with 1012 on shutdown (deviation from the skill's created-in-lifespan line, K001)"
  - "Queue size 256 is a module constant, not a setting"
  - "Handshake uses two short SessionLocal units of work (session resolve, then membership read inside the lock) so no session lives for the socket's life"

requirements-completed: []

duration: 2min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 02: Realtime Spine Tracer, Part 1 Summary

**/ws handshake with same-origin and cookie checks, a hub with bounded per-socket queues, and server-chosen chat subscriptions backed by migration 0004 and the chat models**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-27T21:59:21Z
- **Completed:** 2026-11-27T22:01:48Z
- **Tasks:** 2
- **Files modified:** 14

## Accomplishments
- A signed-in user's socket is accepted through /ws, registered on `user:{id}`, receives a frame queued for it, and leaves no hub state after disconnect.
- The handshake closes before accept when Origin is missing or its host differs from the Host header, or when the session cookie does not resolve.
- Each socket is subscribed to `chat:{id}` for every chat its user belongs to, read through `policy.readable_chat_ids` under the per-user lock before accept.
- Migration 0004 creates chats, chat_members and messages with named constraints (`ck_chats_kind`, `pk_chat_members`, `ck_chat_members_role`, `uq_messages_chat_seq`, `uq_messages_client_msg`, `ck_messages_text_size`) and indexes; `tests/test_migrations.py` finds models and migration in agreement.

## Task Commits

1. **Task 1: tracer, handshake to socket** - `829e5c9` (feat)
2. **Task 2: chat subscriptions (TDD)**
   - schema, membership read and policy - `42342cd` (feat)
   - RED, failing subscription test - `674ebf6` (test)
   - GREEN, subscribe before accept - `26526cb` (feat)

**Plan metadata:** docs commit follows this summary.

## TDD Gate Compliance

RED (`674ebf6`): `test_socket_is_subscribed_to_the_chats_of_its_user` ran against the schema and policy without the subscribe loop and failed on its own assertion (`assert <Connection> in set()` for `chat:{chat_id}`), the planned behavior, not on an import or fixture error. Semantic assessment: target test executed, failed for the intended reason. The schema commit `42342cd` precedes the RED commit because the test cannot be built without the models; it adds no subscription behavior. GREEN (`26526cb`) passes it.

## K020 Proofs

- Task 1: replacing the `finally` `hub.unregister(connection)` with `pass` failed the disconnect assertion (`hub.topics == {}` held `user:1`); restored.
- Task 2: the RED run is the proof; without the subscribe loop the subscription test fails.

## Files Created/Modified
- `backend/app/realtime/hub.py` - Connection (bounded queue, writer, close) and Hub (register, unregister, subscribe, close, user locks), `hub` singleton
- `backend/app/realtime/ws.py` - /ws handshake, writer start, receive loop that discards client frames
- `backend/app/policy.py` - `readable_chat_ids`
- `backend/app/repositories/chat_member.py` - `chat_ids_for_user`
- `backend/migrations/versions/0004_create_chats.py` and the three models
- `backend/tests/conftest.py` - `AsgiSocket`, `ws_connect`, `bob`, `bob_client`, hub reset, `ws_module.SessionLocal` patch
- `backend/tests/test_realtime/test_ws.py` - handshake tracer test and subscription test

## Decisions Made
See `key-decisions`. The `hub` singleton departs from the skill's created-in-lifespan line (RESEARCH Open Question 5, resolved).

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## Known Stubs
None. `AsgiSocket.send_text` has no caller yet; the plan specifies it for the later socket tests.

## Next Phase Readiness
Plan 17 adds `publish`, the event union, the send path, the chat and message repositories and `can_read_chat`/`can_post` on top of this hub, handshake and driver without changing them. MSG-09 and PERF-04 stay open until plan 17 closes the commit-then-publish path.

## Self-Check: PASSED

- Created files exist on disk (hub.py, ws.py, policy.py, chat_member.py, 0004 migration, three models, test_ws.py).
- Commits `829e5c9`, `42342cd`, `674ebf6`, `26526cb` are ancestors of HEAD.
- Full backend suite: 135 passed; `ruff check .` and `mypy app` clean.
