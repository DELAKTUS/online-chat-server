---
phase: "2"
slug: "realtime-room-chat"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: true
wave_0_complete: false
created: "2026-11-28"
---

# Phase 2 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 (session loop) + testcontainers 4.15.0 on postgres:18-alpine, savepoint `db` fixture, in-loop ASGI WebSocket driver (`ws_connect`, plan 02). Frontend: vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom 31.0.1, `fetch` stubbed, `VirtuosoMockContext` for lists, `FakeWebSocket` stub (plan 16). Stack: docker compose + `scripts/ws_smoke.py` + `scripts/explain_plans.py` |
| **Config file** | `backend/pyproject.toml`, `backend/tests/conftest.py`, `frontend/vite.config.ts`, `frontend/src/test-setup.ts` (all exist; plans 02 and 16 extend the two fixtures files) |
| **Quick run command** | `uv --directory backend run pytest -x -q tests/test_realtime tests/test_api/test_messages.py` ; `npm --prefix frontend test -- src/ws` |
| **Full suite command** | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app` ; `npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |
| **Estimated runtime** | ~60 s backend (testcontainer start dominates), ~30 s frontend; compose checks ~2 min with image builds |

---

## Sampling Rate

- **After every task commit:** Run the task's own `<automated>` command (its test file plus ruff/mypy, or lint/build)
- **After every plan wave:** Run both full suite commands
- **Before `/gsd-verify-work`:** Full suites green, `docker compose up -d --build --wait`, `scripts/ws_smoke.py`, the PERF-04 stop/up count check and `scripts/explain_plans.py` (plan 09 commands), then the manual checks below
- **Max feedback latency:** 120 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 02-01-01 | 01 | 1 | UI-02, UI-03 | T-02-SC | Lockfile resolved with --ignore-scripts; nothing installed | lockfile check | `node -e 'const l=require("./frontend/package-lock.json"),p=require("./frontend/package.json");const r=l.packages[""];for(const k of ["dependencies","devDependencies"])for(const[n,v]of Object.entries(p[k])){if(r[k][n]!==v\|\|l.packages["node_modules/"+n].version!==v){console.error("unpinned or mismatched: "+n);process.exit(1)}}console.log("lockfile pins OK")'` | ✅ (package.json) | ⬜ pending |
| 02-01-02 | 01 | 1 | UI-02, UI-03 | T-02-SC | Human approves packages before npm ci | checkpoint (blocking-human) | — | n/a | ⬜ pending |
| 02-01-03 | 01 | 1 | ROOM-01, ROOM-07 | T-02-01 | D-08 one-way door confirmed before migration 0005 | checkpoint (decision, auto_select) | — | n/a | ⬜ pending |
| 02-02-01 | 02 | 1 | MSG-09 | T-02-02 | Origin == Host and cookie before accept; clean unregister on disconnect | ws (in-loop ASGI) | `uv --directory backend run pytest -x -q tests/test_realtime/test_ws.py` | ❌ W0 (created by task) | ⬜ pending |
| 02-02-02 | 02 | 1 | MSG-09, PERF-04 | T-02-04 | Server-chosen topics from `policy.readable_chat_ids` under the user lock, before accept | ws (in-loop ASGI) + migration | `uv --directory backend run pytest -x -q tests/test_realtime/test_ws.py tests/test_migrations.py` | ✅ test_ws.py (task 1) | ⬜ pending |
| 02-03-01 | 03 | 3 | MSG-09, ROOM-07, SESS-02 | T-02-06, T-02-08 | Bounded queue closes 1013; revoke unsubscribes before member.left | hub unit | `uv --directory backend run pytest -x -q tests/test_realtime/test_hub.py` | ❌ W0 (created by task) | ⬜ pending |
| 02-03-02 | 03 | 3 | MSG-09, MSG-10 | T-02-02, T-02-08, T-02-09 | Foreign/missing Origin refused; Pitfall 2 lock; nginx keeps host:port | ws + compose curl | `uv --directory backend run pytest -x -q tests/test_realtime` | ✅ test_ws.py (plan 02) | ⬜ pending |
| 02-04-01 | 04 | 4 | UI-02 | T-02-SC, T-02-12 | npm ci only from the approved lockfile | component | `npm --prefix frontend test -- src/pages/ProfilePage.test.tsx` | ✅ (moved test) | ⬜ pending |
| 02-04-02 | 04 | 4 | UI-02, UI-08 | — | N/A | component + dist grep | `npm --prefix frontend test -- src/App.test.tsx src/pages/ProfilePage.test.tsx` | ✅ App.test.tsx | ⬜ pending |
| 02-05-01 | 05 | 4 | ROOM-07 | T-02-16 | Composite FK keeps the owner a member | migration + db constraint | `uv --directory backend run pytest -x -q tests/test_api/test_rooms.py tests/test_migrations.py` | ❌ W0 (created by task) | ⬜ pending |
| 02-05-02 | 05 | 4 | ROOM-01 | T-02-15, T-02-16 | Owner from session; unique lowercase names 409 | api + ws | `uv --directory backend run pytest -x -q tests/test_api/test_rooms.py` | ✅ (task 1) | ⬜ pending |
| 02-06-01 | 06 | 4 | SESS-02 | T-02-17, T-02-18 | Own sessions only; sockets closed 4401 after commit; handshake re-check | api + ws | `uv --directory backend run pytest -x -q tests/test_api/test_sessions.py tests/test_realtime/test_ws.py` | ✅ test_sessions.py | ⬜ pending |
| 02-06-02 | 06 | 4 | SESS-02 | T-02-17 | Sign-out and reset close sockets 4401 | api + ws | `uv --directory backend run pytest -x -q tests/test_api/test_auth.py tests/test_api/test_password_reset.py tests/test_api/test_sessions.py` | ✅ test_auth.py, test_password_reset.py | ⬜ pending |
| 02-07-01 | 07 | 6 | ROOM-04 | T-02-20, T-02-23 | Private and banned joins refused under the rooms row lock | api + ws + policy | `uv --directory backend run pytest -x -q tests/test_api/test_room_membership.py tests/test_policy.py` | ❌ W0 (created by task) | ⬜ pending |
| 02-07-02 | 07 | 6 | ROOM-07 | T-02-21, T-02-22 | Leaver unsubscribed after commit; owner refused | api + ws + policy | `uv --directory backend run pytest -x -q tests/test_api/test_room_membership.py tests/test_policy.py tests/test_api/test_rooms.py` | ✅ (task 1) | ⬜ pending |
| 02-08-01 | 08 | 6 | UI-02 | T-02-24 | Members and chat list scoped by membership | api | `uv --directory backend run pytest -x -q tests/test_api/test_chats.py` | ❌ W0 (created by task) | ⬜ pending |
| 02-08-02 | 08 | 6 | MSG-06, MSG-08, MSG-10 | T-02-24, T-02-25, T-02-26 | can_read_chat before history; bounded params; gapless seq | api + committing service test | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py tests/test_services/test_message.py` | ✅ test_messages.py (plan 17) | ⬜ pending |
| 02-09-01 | 09 | 7 | MSG-09 | T-02-27 | N/A | openapi unit + gen:api + build | `uv --directory backend run pytest -x -q tests/test_openapi.py` | ❌ W0 (created by task) | ⬜ pending |
| 02-09-02 | 09 | 7 | MSG-09, SESS-02, PERF-04 | T-02-29 | 4401 on logout and foreign Origin refused through nginx | compose smoke | `docker compose up -d --build --wait && cat scripts/ws_smoke.py \| docker compose exec -T backend python -I -` | ❌ W0 (created by task) | ⬜ pending |
| 02-09-03 | 09 | 7 | MSG-10 (K029) | T-02-28 | Seed rolled back; compose DB unchanged | EXPLAIN on seeded compose DB | `docker compose up -d --build --wait && before=$(docker compose exec -T db psql -U chat -d chat -tAc 'select count(*) from users')` | ❌ W0 (created by task) | ⬜ pending |
| 02-10-01 | 10 | 8 | UI-02, UI-03 | T-02-30 | Room names rendered as text | component | `npm --prefix frontend test -- src/components/Sidebar.test.tsx` | ❌ W0 (created by task) | ⬜ pending |
| 02-10-02 | 10 | 8 | ROOM-01 | T-02-31 | Server re-validates room fields | component | `npm --prefix frontend test -- src/components/CreateRoomDialog.test.tsx src/components/Sidebar.test.tsx` | ❌ W0 (created by task) | ⬜ pending |
| 02-11-01 | 11 | 8 | ROOM-02, ROOM-04 | T-02-32 | Descriptions rendered as text | component | `npm --prefix frontend test -- src/pages/PublicRoomsPage.test.tsx` | ❌ W0 (created by task) | ⬜ pending |
| 02-11-02 | 11 | 8 | ROOM-03 | T-02-33 | Debounced, 100-char search | component (fake timers) | `npm --prefix frontend test -- src/pages/PublicRoomsPage.test.tsx` | ✅ (task 1) | ⬜ pending |
| 02-12-01 | 12 | 8 | SESS-02 | T-02-34 | Server scopes the delete | component | `npm --prefix frontend test -- src/pages/SessionsPage.test.tsx` | ✅ SessionsPage.test.tsx | ⬜ pending |
| 02-13-01 | 13 | 9 | MSG-06, MSG-08, MSG-10, UI-02, UI-08 | T-02-35 | Message text plain, no raw HTML | component (Virtuoso mock) | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx` | ❌ W0 (created by task) | ⬜ pending |
| 02-13-02 | 13 | 9 | UI-02 | T-02-36 | Landing re-checks the chat list | component | `npm --prefix frontend test` | ✅ App.test.tsx | ⬜ pending |
| 02-14-01 | 14 | 9 | UI-02 | — | N/A | component (Virtuoso mock) | `npm --prefix frontend test -- src/components/RightPanel.test.tsx` | ❌ W0 (created by task) | ⬜ pending |
| 02-14-02 | 14 | 9 | ROOM-07 | T-02-37, T-02-38 | Confirmation, focus on Cancel; server refuses owner | component | `npm --prefix frontend test -- src/components/RightPanel.test.tsx` | ✅ (task 1) | ⬜ pending |
| 02-15-01 | 15 | 10 | MSG-01 | T-02-39 | Byte limit before send | component | `npm --prefix frontend test -- src/components/Composer.test.tsx` | ❌ W0 (created by task) | ⬜ pending |
| 02-15-02 | 15 | 10 | MSG-01, MSG-10 | T-02-40 | Retry reuses client_msg_id | component | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components/Composer.test.tsx` | ✅ ChatPage.test.tsx (plan 13) | ⬜ pending |
| 02-16-01 | 16 | 11 | MSG-09, ROOM-07 | T-02-41 | Revocation drops caches in every tab | unit (QueryClient) | `npm --prefix frontend test -- src/ws/events.test.ts src/pages/ChatPage.test.tsx` | ❌ W0 (created by task) | ⬜ pending |
| 02-16-02 | 16 | 11 | MSG-10, SESS-02 | T-02-41, T-02-42, T-02-43 | 4401 stops reconnect; same-origin socket, no token in URL | unit (FakeWebSocket, fake timers) | `npm --prefix frontend test` | ❌ W0 (created by task) | ⬜ pending |
| 02-17-01 | 17 | 2 | MSG-09 | T-02-06 | Publish reaches only the topic's subscribers and never awaits a socket; a failure after commit is logged, not raised | ws (in-loop ASGI) | `uv --directory backend run pytest -x -q tests/test_realtime/test_ws.py` | ✅ test_ws.py (plan 02) | ⬜ pending |
| 02-17-02 | 17 | 2 | MSG-01, MSG-06, MSG-09 | T-02-03 | Membership checked on send; publish only after commit | ws (in-loop ASGI) | `uv --directory backend run pytest -x -q tests/test_realtime/test_ws.py tests/test_migrations.py` | ✅ test_ws.py (plan 02) | ⬜ pending |
| 02-17-03 | 17 | 2 | MSG-01 | T-02-03, T-02-05, T-02-07 | Non-member 403, NUL/blank/over-3072-byte 422, duplicate 409 | api + policy | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py tests/test_policy.py` | ❌ W0 (created by task) | ⬜ pending |
| 02-18-01 | 18 | 5 | ROOM-02, ROOM-03, ROOM-04 | T-02-13, T-02-14 | Private rooms never in catalog; autoescaped search | api + policy | `uv --directory backend run pytest -x -q tests/test_api/test_rooms.py tests/test_policy.py` | ✅ test_rooms.py (plan 05), test_policy.py (plan 17) | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

No separate Wave 0 plan: every task creates the test file it verifies with before or with its implementation (tdd tasks), and no `<automated>` is a MISSING sentinel. The shared infrastructure is built inside the plans that first need it:

- [ ] `backend/tests/conftest.py` — in-loop ASGI socket driver `AsgiSocket`/`ws_connect`, `SessionLocal` patch for `app.realtime.ws`, hub-reset autouse fixture, `bob`/`bob_client` (plan 02 Task 1)
- [ ] `backend/tests/test_realtime/__init__.py`, `test_ws.py` (plan 02), `test_hub.py` (plan 03)
- [ ] Committing-connection fixture for concurrent sends, module-local in `backend/tests/test_services/test_message.py` (plan 08)
- [ ] `frontend/src/test-setup.ts` `FakeWebSocket` stub (plan 16); `VirtuosoMockContext` wrapping inline in list tests (plans 13, 14)
- [ ] `npm ci` of radix-ui 1.8.1, react-virtuoso 4.18.24, zustand 5.1.0 after the plan 01 blocking-human check (plan 04)
- [ ] `scripts/ws_smoke.py`, `scripts/explain_plans.py` (plan 09)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live delivery in two real browsers | MSG-01, MSG-09 | Real browser sockets, focus and rendering are not exercised by jsdom | Browsers A and B in the same public room: A sends a multiline message with emoji; it appears in B within 3 s, in order, line breaks and emoji intact |
| Offline catch-up | MSG-08 | Needs closed tabs and a later visit | Close every B tab; A sends 3 messages; B opens the app and sees all 3 once |
| Reconnect exactly once | MSG-10 | Needs a real server outage | With B open run `docker compose stop backend`, wait ~10 s, `docker compose start backend`: B shows "Reconnecting…", then every missed message once; a send during the outage ends "Not sent" and Retry works after reconnect |
| Persistence across restart | PERF-04 | Whole-stack restart seen in the UI | `docker compose stop && docker compose up -d --wait`: room history unchanged |
| Session logout cuts the other browser | SESS-02 | Two browsers and the login notice | From A's Sessions screen log out B's session: B's tabs load /login?session=ended with "Your session has ended. Sign in again." within a second; the tab that signs itself out does not show that notice |
| Accordion compaction and leave flow | UI-03, ROOM-07 | Visual compaction and focus behaviour | Enter a room: only its group stays open; Leave: dialog with Cancel focused; the room drops from every tab of that user and the tab that had it open shows "You left #name" |
| Classic look and other hosts | UI-08, MSG-09 | Visual judgment; host-dependent Origin | Dense, flat layout with no avatars, bubbles, cards or shadows; open via http://127.0.0.1:8080 too and confirm realtime still works |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies (checkpoint tasks in plan 01 excepted)
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (none exist)
- [x] No watch-mode flags (`vitest run` via `npm test`, `pytest -x -q`)
- [x] Feedback latency < 120s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
