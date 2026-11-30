---
phase: "7"
slug: "friends-user-bans-and-personal-dialogs"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-29"
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (backend, real postgres:18-alpine); vitest 5.1.2 + Testing Library 16.3.3 + jsdom 31.0.1 (frontend) |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`); `frontend/vite.config.ts` (`test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"] }`) |
| **Quick run command** | `uv --directory backend run pytest -x -q <touched test files>` / `npm --prefix frontend test -- <touched test files>` |
| **Full suite command** | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app` and `npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |
| **Estimated runtime** | quick runs ~5-20 s (one Postgres container per session); full suites ~1-2 min; compose checks (plan 15) several minutes with an image build |

---

## Sampling Rate

- **After every task commit:** the task's own `<automated>` command (quick run of the touched area plus lint/type check; frontend tasks also build and grep the bundle for their labels)
- **After every plan wave:** both full suite commands
- **Before `/gsd-verify-work`:** both full suites green, plan 15's EXPLAIN and ws smoke green, and the plan 15 human check done
- **Max feedback latency:** ~20 s for a quick run (container start dominates); compose checks are per-plan, not per-task

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 7-01-01 | 01 | 1 | FRND-02 | T-07-03, T-07-05 | events only to sender and recipient; exact username lookup; send write step never commits; a failed publish never fails the 201 | API + WS + migration + service | `uv --directory backend run pytest -x -q tests/test_api/test_friend_requests.py tests/test_openapi.py tests/test_migrations.py tests/test_services/test_friend_request.py && test "$(uv --directory backend run alembic heads \| grep -c head)" = 1 && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_friend_requests.py and test_services/test_friend_request.py created in this task | ⬜ pending |
| 7-01-02 | 01 | 1 | FRND-02 | T-07-02 | text trimmed, capped at 500, NUL refused | schema + API | `uv --directory backend run pytest -x -q tests/test_schemas/test_friend_request.py tests/test_api/test_friend_requests.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_schemas/test_friend_request.py created in this task | ⬜ pending |
| 7-01-03 | 01 | 1 | FRND-04 | T-07-01 | delete only by sender or recipient; 404 otherwise; a failed publish never fails the 204 | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_friend_requests.py tests/test_openapi.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-02-01 | 02 | 2 | FRND-04, FRND-06 | T-07-06 | pair invariants are DB constraints with cascades | repository + migration | `uv --directory backend run pytest -x -q tests/test_repositories/test_friendship.py tests/test_migrations.py && test "$(uv --directory backend run alembic heads \| grep -c head)" = 1 && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_repositories/test_friendship.py created in this task | ⬜ pending |
| 7-02-02 | 02 | 2 | FRND-02, FRND-06, FRND-09 | T-07-06..T-07-08 | one predicate; pair lock first; one 403 text for both ban directions | policy + API | `uv --directory backend run pytest -x -q tests/test_api/test_friend_requests.py tests/test_policy.py tests/test_repositories/test_friendship.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-03-01 | 03 | 3 | FRND-04, MSG-02 | T-07-09, T-07-10 | accept only by the recipient; two-member dialog; a failed publish never fails the 204 | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_friend_requests.py tests/test_openapi.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-03-02 | 03 | 3 | MSG-02, FRND-04 | T-07-11, T-07-12 | ban refuses accept before writes; no admin in dialogs; step never commits | API + service | `uv --directory backend run pytest -x -q tests/test_api/test_friend_requests.py tests/test_api/test_dialogs.py tests/test_services/test_friend_request.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_dialogs.py created in this task (test_services/test_friend_request.py from plan 01) | ⬜ pending |
| 7-04-01 | 04 | 4 | FRND-01, NOTF-02 | T-07-13 | chat list scoped to the caller | API | `uv --directory backend run pytest -x -q tests/test_api/test_chats.py tests/test_repositories/test_chat_member.py tests/test_api/test_dialogs.py tests/test_api/test_room_membership.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-04-02 | 04 | 4 | MSG-02 | T-07-14 | N/A (UI follows server flags) | vitest | `npm --prefix frontend run gen:api && npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components/Sidebar.test.tsx src/pages/PrivateRoomsPage.test.tsx src/ws/events.test.ts && npm --prefix frontend run lint && npm --prefix frontend run build` | ✅ | ⬜ pending |
| 7-05-01 | 05 | 5 | FRND-07, FRND-09 | T-07-16, T-07-17 | read-only dialog refuses send, edit, delete, upload; reads stay | policy + API | `uv --directory backend run pytest -x -q tests/test_policy.py tests/test_api/test_dialogs.py tests/test_api/test_messages.py tests/test_api/test_attachments.py tests/test_api/test_attachment_access.py tests/test_services/test_message.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-05-02 | 05 | 5 | FRND-09, MSG-02 | T-07-16, T-07-18 | typing dropped; room-only routes 404 on a dialog | WS + API | `uv --directory backend run pytest -x -q tests/test_realtime/test_typing.py tests/test_api/test_dialogs.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-06-01 | 06 | 6 | FRND-05, FRND-07 | T-07-20, T-07-22 | only the pair is changed and told; remove write step never commits | API + WS + service | `uv --directory backend run pytest -x -q tests/test_api/test_friends.py tests/test_services/test_friendship.py tests/test_openapi.py tests/test_api/test_chats.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_friends.py and test_services/test_friendship.py created in this task | ⬜ pending |
| 7-06-02 | 06 | 6 | FRND-06 | T-07-21 | directed invitation ban | API | `uv --directory backend run pytest -x -q tests/test_api/test_room_invitations.py tests/test_policy.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-07-01 | 07 | 7 | FRND-06, FRND-07 | T-07-23, T-07-26 | no ban event to the banned user; rooms untouched; ban write step never commits | API + WS + service | `uv --directory backend run pytest -x -q tests/test_api/test_user_bans.py tests/test_services/test_user_ban.py tests/test_openapi.py tests/test_api/test_friend_requests.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_user_bans.py and test_services/test_user_ban.py created in this task | ⬜ pending |
| 7-07-02 | 07 | 7 | FRND-06 | T-07-24, T-07-25 | requests and invitations from the banned user removed in the same transaction | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_user_bans.py tests/test_api/test_room_invitations.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-08-01 | 08 | 8 | FRND-08 | T-07-27, T-07-28 | bans listed and lifted only by the banner | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_user_bans.py tests/test_openapi.py tests/test_api/test_chats.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-08-02 | 08 | 8 | FRND-06, FRND-04 | T-07-29 | pair lock serialises accept and ban | concurrency (two connections) | `uv --directory backend run pytest -x -q tests/test_services/test_pair_lock.py tests/test_api/test_friend_requests.py tests/test_api/test_user_bans.py && uv --directory backend run ruff check .` | ❌ test_services/test_pair_lock.py created in this task | ⬜ pending |
| 7-09-01 | 09 | 9 | PRES-01, FRND-01 | T-07-30, T-07-31 | presence leaves a frozen dialog; handshake rebuild; the hide survives a failed publish and a racing handshake | WS | `uv --directory backend run pytest -x -q tests/test_api/test_presence.py tests/test_realtime tests/test_policy.py tests/test_api/test_friends.py tests/test_api/test_user_bans.py tests/test_api/test_friend_requests.py tests/test_services && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-09-02 | 09 | 9 | PRES-01 | T-07-30 | snapshot drops former friends | API | `uv --directory backend run pytest -x -q tests/test_api/test_presence.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 7-10-01 | 10 | 10 | FRND-02, FRND-04 | T-07-32 | plain-text rendering | vitest + bundle labels | `npm --prefix frontend run gen:api && npm --prefix frontend test -- src/pages/ContactsPage.test.tsx src/ws/events.test.ts src/components/AppLayout.test.tsx src/App.test.tsx && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'Add friend by username' 'Message (optional)' 'Send request' 'Friend request sent to ' 'Incoming requests' 'No incoming requests'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ❌ ContactsPage.test.tsx created in this task | ⬜ pending |
| 7-10-02 | 10 | 10 | FRND-04 | T-07-33 | N/A (server decides) | vitest + bundle labels | `npm --prefix frontend test -- src/pages/ContactsPage.test.tsx src/ws/socket.test.ts && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'Outgoing requests' 'No outgoing requests' 'Cancel request'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-11-01 | 11 | 11 | FRND-01, FRND-05, FRND-06 | T-07-34, T-07-35 | ban and remove confirm | vitest + bundle labels | `npm --prefix frontend test -- src/pages/ContactsPage.test.tsx src/ws/events.test.ts src/chats && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'Friends' 'No friends yet' 'Remove friend' 'Ban user' ' will no longer be able to message you, send you friend requests or invite you to rooms. Your friendship ends and your conversation becomes read-only. Unbanning does not restore the friendship.' ' from friends?' 'Your conversation with ' ' becomes read-only. You can send a new friend request later.'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-11-02 | 11 | 11 | FRND-06, FRND-08 | T-07-34 | N/A (server decides) | vitest + bundle labels | `npm --prefix frontend test -- src/pages/ContactsPage.test.tsx src/ws && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'Banned users' 'No banned users' 'Ban by username' 'Unban'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-12-01 | 12 | 12 | FRND-01, NOTF-02, PRES-01, FRND-07 | T-07-36, T-07-37 | no glyph on past dialogs | vitest + bundle labels | `npm --prefix frontend test -- src/components/Sidebar.test.tsx src/components/RightPanel.test.tsx && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'PAST DIALOGS' ' (read-only)' 'deleted user'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-12-02 | 12 | 12 | FRND-05, FRND-06 | T-07-37 | N/A | vitest + bundle labels | `npm --prefix frontend test -- src/components/Sidebar.test.tsx && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'Contact actions'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-13-01 | 13 | 12 | MSG-02, PRES-01 | T-07-39 | no room controls in a dialog | vitest + bundle labels | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components/RightPanel.test.tsx && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'deleted user (read-only)' 'Members (2)'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-13-02 | 13 | 12 | FRND-07, FRND-09 | T-07-38 | server refusal text shown on the failed row; pending upload discarded on freeze | vitest + bundle labels | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/state src/components && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'This conversation is read-only. You can no longer send messages here.'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-14-01 | 14 | 13 | FRND-03, FRND-06 | T-07-41 | two user-level items only | vitest + bundle labels | `npm --prefix frontend test -- src/components/RightPanel.test.tsx && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'Send friend request'; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ✅ | ⬜ pending |
| 7-14-02 | 14 | 13 | FRND-03 | T-07-40 | refusals from the server | vitest + bundle labels | `npm --prefix frontend test -- src/components/MemberMenu.test.tsx src/components/RightPanel.test.tsx && npm --prefix frontend run lint && npm --prefix frontend run build && for l in 'Send friend request to '; do grep -rqF "$l" frontend/dist/assets \|\| { echo "missing label: $l"; exit 1; }; done` | ❌ MemberMenu.test.tsx created in this task | ⬜ pending |
| 7-15-01 | 15 | 14 | FRND-01, FRND-09, NOTF-02 | T-07-42, T-07-43 | explain run rolled back; counts equal before and after | EXPLAIN (compose) | `docker compose up -d --build --wait && before=$(docker compose exec -T db psql -U chat -d chat -tAc 'select (select count(*) from users), (select count(*) from rooms), (select count(*) from chats), (select count(*) from chat_members), (select count(*) from messages), (select count(*) from room_bans), (select count(*) from room_invitations), (select count(*) from friend_requests), (select count(*) from friendships), (select count(*) from user_bans), (select count(*) from dm_pairs), (select coalesce(sum(last_read_seq), 0) from chat_members)') && cat scripts/explain_plans.py \| docker compose exec -T backend python -I -c 'import sys; sys.path.append("/app"); exec(sys.stdin.read())' && after=$(docker compose exec -T db psql -U chat -d chat -tAc 'select (select count(*) from users), (select count(*) from rooms), (select count(*) from chats), (select count(*) from chat_members), (select count(*) from messages), (select count(*) from room_bans), (select count(*) from room_invitations), (select count(*) from friend_requests), (select count(*) from friendships), (select count(*) from user_bans), (select count(*) from dm_pairs), (select coalesce(sum(last_read_seq), 0) from chat_members)') && test "$before" = "$after"` | ✅ | ⬜ pending |
| 7-15-02 | 15 | 14 | FRND-02, FRND-04, FRND-06, FRND-07, FRND-09 | T-07-23 | no ban event to the banned user through nginx | compose smoke + human check | `docker compose up -d --build --wait && cat scripts/ws_smoke.py \| docker compose exec -T backend python -I -` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements: the testcontainers `db` fixture, `ws_connect`, the `user`/`bob`/`carol`/`dave` fixtures with their clients, the importable helpers `open_socket`, `next_event`, `send`, `make_room` (`backend/tests/test_api/test_room_membership.py`) and `assert_nothing_pending` (`backend/tests/test_api/test_room_invitations.py`), the `upload` fixture, and on the frontend `renderAt`, `jsonResponse`, `sentRequest`, `FakeWebSocket` and `VirtuosoMockContext.Provider`. Plan 03 adds the `befriend` helper that plans 04 to 09 import. Every new test file is written by the task that needs it, test first. The pair-lock race cannot be shown by the savepoint `db` fixture (one connection), so plan 08 Task 2 opens two connections from `db_engine` and cleans its committed rows up.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Two browsers: request with message, accept, presence and AFK in CONTACTS, dialog text and image with unread, reply/edit/delete, third user refused, member menu items, ban with the dialog open (live read-only notice, PAST DIALOGS, no ban notice for the banned user), unban without restored friendship, re-friend restores writing | FRND-01 to FRND-09, MSG-02, NOTF-02, PRES-01 (SC1 to SC5) | real browsers, live sockets, presence timing and layout | Plan 15 Task 2 human check |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (none)
- [x] No watch-mode flags (`vitest run`, `pytest -x -q`)
- [ ] Feedback latency < 4s (quick runs take ~5-20 s because of the Postgres container start)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
