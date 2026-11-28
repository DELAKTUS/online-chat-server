---
phase: "6"
slug: "private-rooms-and-moderation"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-28"
---

# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (backend, real postgres:18-alpine); vitest 5.1.2 + Testing Library 16.3.3 + jsdom 31.0.1 (frontend) |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`); `frontend/vite.config.ts` (`test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"] }`) |
| **Quick run command** | `uv --directory backend run pytest -x -q <touched test files>` / `npm --prefix frontend test -- <touched test files>` |
| **Full suite command** | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app` and `npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |
| **Estimated runtime** | quick runs ~5-20 s (one Postgres container per session); full suites ~1-2 min; compose checks (plan 12) several minutes with an image build |

---

## Sampling Rate

- **After every task commit:** the task's own `<automated>` command (quick run of the touched area plus lint/type check)
- **After every plan wave:** both full suite commands
- **Before `/gsd-verify-work`:** both full suites green, plan 12's EXPLAIN and ws smoke green, plan 13 green once Phase 5 is built, and the human check of plan 12 done
- **Max feedback latency:** ~20 s for a quick run (container start dominates); compose checks are per-plan, not per-task

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 6-01-01 | 01 | 1 | MOD-05, MOD-06, MOD-09 | T-06-01, T-06-02 | ban by admins only; revoked sockets get no room frames; 403 on direct requests | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_room_moderation.py tests/test_api/test_room_membership.py tests/test_realtime tests/test_openapi.py` | ❌ test_room_moderation.py created in this task | ⬜ pending |
| 6-01-02 | 01 | 1 | MOD-01, MOD-05, MOD-06 | T-06-01, T-06-03, T-06-04 | D-01 matrix in policy; owner never removable; leave locks the room | API + policy | `uv --directory backend run pytest -x -q tests/test_api/test_room_moderation.py tests/test_policy.py tests/test_api/test_room_membership.py tests/test_api/test_rooms.py` | ✅ (extends Task 1 files) | ⬜ pending |
| 6-02-01 | 02 | 2 | ROOM-06 | T-06-07, T-06-08 | invitation key and cascades in the DB | repository + migration | `uv --directory backend run pytest -x -q tests/test_repositories/test_room_invitation.py tests/test_repositories/test_user.py tests/test_migrations.py && test "$(uv --directory backend run alembic heads \| grep -c head)" = 1` | ❌ test_room_invitation.py created in this task | ⬜ pending |
| 6-02-02 | 02 | 2 | MOD-01 | T-06-06 | owner row pinned to admin by FK | repository + migration | `uv --directory backend run pytest -x -q && test "$(uv --directory backend run alembic heads \| grep -c head)" = 1` | ❌ test_room.py created in this task | ⬜ pending |
| 6-03-01 | 03 | 3 | MOD-02, MOD-03, MOD-01 | T-06-09 | role change by admins only; owner and self protected | API + WS + policy | `uv --directory backend run pytest -x -q tests/test_api/test_room_roles.py tests/test_api/test_room_moderation.py tests/test_policy.py tests/test_openapi.py` | ❌ test_room_roles.py created in this task | ⬜ pending |
| 6-03-02 | 03 | 3 | MOD-04 | T-06-10 | admin delete only in rooms of the admin | API + policy | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py tests/test_policy.py tests/test_services/test_message.py` | ✅ | ⬜ pending |
| 6-04-01 | 04 | 4 | MOD-07 | T-06-12, T-06-14 | ban list for admins only, bounded paging | API | `uv --directory backend run pytest -x -q tests/test_api/test_room_bans.py tests/test_migrations.py tests/test_api/test_room_moderation.py` | ❌ test_room_bans.py created in this task | ⬜ pending |
| 6-04-02 | 04 | 4 | MOD-08, MOD-05 | T-06-13 | unban by admins only | API | `uv --directory backend run pytest -x -q tests/test_api/test_room_bans.py tests/test_api/test_room_membership.py tests/test_policy.py` | ✅ | ⬜ pending |
| 6-05-01 | 05 | 5 | ROOM-06 | T-06-19 | username lowercased and pattern-checked; 404 helper | schema + service | `uv --directory backend run pytest -x -q tests/test_schemas tests/test_api/test_auth.py tests/test_repositories/test_user.py` | ❌ test_schemas/test_room_invitation.py created in this task | ⬜ pending |
| 6-05-02 | 05 | 5 | ROOM-06, ROOM-05 | T-06-15..T-06-18 | invite only by members of private rooms; event to invitee only | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_room_invitations.py tests/test_openapi.py tests/test_policy.py tests/test_schemas` | ❌ test_room_invitations.py created in this task | ⬜ pending |
| 6-06-01 | 06 | 6 | ROOM-05 | T-06-21 | join keeps its policy after the split | API + policy | `uv --directory backend run pytest -x -q tests/test_api/test_room_membership.py tests/test_api/test_rooms.py tests/test_policy.py tests/test_api/test_room_moderation.py` | ✅ | ⬜ pending |
| 6-06-02 | 06 | 6 | ROOM-06, ROOM-05 | T-06-20..T-06-23 | accept keyed on the session user; accept is one transaction; decline private to the invitee | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_room_invitations.py tests/test_api/test_room_membership.py tests/test_openapi.py tests/test_realtime` | ✅ | ⬜ pending |
| 6-07-01 | 07 | 7 | ROOM-09, ROOM-05 | T-06-24, T-06-27 | settings owner-only; invitations dropped on switch to public; room.updated published after the commit | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_room_settings.py tests/test_api/test_rooms.py tests/test_openapi.py tests/test_api/test_room_invitations.py` | ❌ test_room_settings.py created in this task | ⬜ pending |
| 6-07-02 | 07 | 7 | ROOM-08, MOD-09 | T-06-24..T-06-26 | delete owner-only; no rows left; one frame per socket; the delete step never commits | API + WS + hub + service | `uv --directory backend run pytest -x -q tests/test_api/test_room_delete.py tests/test_services/test_room.py tests/test_realtime tests/test_api/test_room_moderation.py tests/test_api/test_room_membership.py` | ❌ test_room_delete.py and test_services/test_room.py created in this task | ⬜ pending |
| 6-08-01 | 08 | 8 | UI-07, MOD-05, MOD-06, MOD-09 | T-06-28..T-06-30 | names as text; server decides; notice never names the admin; notice stored only in the tab with the room open and dropped when it closes (D-30) | vitest | `npm --prefix frontend run gen:api && npm --prefix frontend test -- src/rooms src/components/RightPanel.test.tsx src/ws/events.test.ts src/pages/ChatPage.test.tsx` | ❌ ManageRoomDialog.test.tsx created in this task | ⬜ pending |
| 6-08-02 | 08 | 8 | UI-07, MOD-02, MOD-03 | T-06-28 | N/A | vitest | `npm --prefix frontend test -- src/rooms src/ws src/components/RightPanel.test.tsx` | ✅ | ⬜ pending |
| 6-09-01 | 09 | 9 | UI-07, MOD-07, MOD-08, MOD-03 | T-06-31 | names as text | vitest | `npm --prefix frontend test -- src/rooms` | ✅ | ⬜ pending |
| 6-09-02 | 09 | 9 | UI-07, ROOM-08, ROOM-09 | T-06-32, T-06-33 | server refuses non-owners | vitest | `npm --prefix frontend test -- src/rooms src/ws src/components` | ✅ | ⬜ pending |
| 6-10-01 | 10 | 10 | ROOM-06 | T-06-34 | N/A | vitest | `npm --prefix frontend test -- src/ws src/components` | ✅ | ⬜ pending |
| 6-10-02 | 10 | 10 | ROOM-06, ROOM-05 | T-06-34, T-06-35 | names as text | vitest | `npm --prefix frontend test` | ❌ PrivateRoomsPage.test.tsx created in this task | ⬜ pending |
| 6-11-01 | 11 | 11 | ROOM-06, UI-07 | T-06-37, T-06-38 | input validated by the server | vitest | `npm --prefix frontend test -- src/rooms src/components` | ✅ | ⬜ pending |
| 6-11-02 | 11 | 11 | MOD-04 | T-06-36 | server decides delete | vitest | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components` | ✅ | ⬜ pending |
| 6-12-01 | 12 | 12 | MOD-05, MOD-07, ROOM-06, ROOM-08 | T-06-39 | explain run rolled back; counts equal before and after | EXPLAIN | `docker compose up -d --build --wait && before=$(docker compose exec -T db psql -U chat -d chat -tAc 'select (select count(*) from users), (select count(*) from rooms), (select count(*) from chats), (select count(*) from chat_members), (select count(*) from messages), (select count(*) from room_bans), (select count(*) from room_invitations), (select coalesce(sum(last_read_seq), 0) from chat_members)') && cat scripts/explain_plans.py \| docker compose exec -T backend python - && after=$(docker compose exec -T db psql -U chat -d chat -tAc 'select (select count(*) from users), (select count(*) from rooms), (select count(*) from chats), (select count(*) from chat_members), (select count(*) from messages), (select count(*) from room_bans), (select count(*) from room_invitations), (select coalesce(sum(last_read_seq), 0) from chat_members)') && test "$before" = "$after"` | ✅ | ⬜ pending |
| 6-12-02 | 12 | 12 | MOD-09, MOD-05, MOD-08, ROOM-08 | T-06-40 | ban and delete reach an open socket through nginx within 3 s | compose smoke + human check | `docker compose up -d --build --wait && cat scripts/ws_smoke.py \| docker compose exec -T backend python -I -` | ✅ | ⬜ pending |
| 6-13-01 | 13 | 13 | ROOM-08 | T-06-42, T-06-43 | rows and blobs gone; unlink only DB keys | API + file system | `uv --directory backend run pytest -x -q tests/test_api/test_room_files.py tests/test_api/test_room_delete.py tests/test_migrations.py` | ❌ test_room_files.py created in this task | ⬜ pending |
| 6-13-02 | 13 | 13 | MOD-09, ROOM-08 | T-06-41 | download 403 right after a ban; no-cache | API | `uv --directory backend run pytest -x -q tests/test_api/test_room_files.py tests/test_api/test_messages.py tests/test_api/test_room_moderation.py` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements: the testcontainers `db` fixture, `ws_connect`/`AsgiSocket`, the `user`/`bob` client fixtures, the importable helpers `make_room`, `open_socket`, `next_event` and `send` in `backend/tests/test_api/test_room_membership.py`, `make_room`/`make_chat` in `backend/tests/test_policy.py`, and on the frontend `renderAt`, `jsonResponse`, `sentRequest`, `FakeWebSocket` and inline `VirtuosoMockContext.Provider`. Plan 01 adds the `carol` and `carol_client` fixtures in the task that first needs a third user. Every new test file is written by the task that needs it, test first; no task depends on a file another task has not created. Lock behaviour cannot be shown by the savepoint fixture (RESEARCH Pitfall 11); the concurrency edges are backstop truths proved by Phase 8's two-connection tests.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Two browsers: invite, accept, role changes, ban with the room open, unban, visibility switch and delete, each reaching the other browser within about 2 s with the D-29 notices | ROOM-05, ROOM-06, ROOM-08, ROOM-09, MOD-02, MOD-03, MOD-05, MOD-06, MOD-07, MOD-08, MOD-09, UI-07 (SC1 to SC5) | real browsers, live sockets and the layout of the Manage room dialog | Plan 12 Task 2 human check |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (none)
- [x] No watch-mode flags (`vitest run`, `pytest -x -q`)
- [ ] Feedback latency < 4s (quick runs take ~5-20 s because of the Postgres container start)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
