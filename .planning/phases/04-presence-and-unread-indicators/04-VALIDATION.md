---
phase: "4"
slug: "presence-and-unread-indicators"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-28"
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (backend, real postgres:18-alpine); vitest 5.1.2 + Testing Library 16.3.3 + jsdom 31.0.1 (frontend) |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`); `frontend/vite.config.ts` (`test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"] }`) |
| **Quick run command** | `uv --directory backend run pytest -x -q <touched test files>` / `npm --prefix frontend test -- <touched test files>` |
| **Full suite command** | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app` and `npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |
| **Estimated runtime** | quick runs ~5-20 s (the backend session starts one Postgres container; grace-timer tests sleep up to 0.5 s); full suites ~1-2 min; compose checks (plan 04) several minutes with an image build |

---

## Sampling Rate

- **After every task commit:** the task's own `<automated>` command (quick run of the touched area plus lint/type check)
- **After every plan wave:** both full suite commands
- **Before `/gsd-verify-work`:** both full suites green, plan 04's ws smoke and EXPLAIN check green, and the human checks below done
- **Max feedback latency:** ~20 s for a quick run (container start dominates); compose checks are per-plan, not per-task

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 4-01-01 | 01 | 1 | PRES-02, PRES-04, PRES-05 | T-04-01, T-04-02, T-04-04 | presence reaches only sockets on the user's own topics; idle_ms clamped; ping flags guarded | WS | `uv --directory backend run pytest -x -q tests/test_realtime tests/test_openapi.py` | ❌ test_activity.py created in this task | ⬜ pending |
| 4-01-02 | 01 | 1 | PRES-03, PRES-04 | T-04-03 | events only on change; sweep task cancelled on shutdown | unit (fake clock) | `uv --directory backend run pytest -x -q tests/test_realtime/test_presence.py tests/test_core/test_lifespan.py tests/test_realtime/test_activity.py` | ❌ created in this task | ⬜ pending |
| 4-02-01 | 02 | 2 | NOTF-03 | T-04-05..08 | read moves only the member's own cursor, forward, clamped; event to user:{id} only | WS + service | `uv --directory backend run pytest -x -q tests/test_realtime tests/test_services/test_chat.py tests/test_openapi.py` | ❌ test_read.py, test_chat.py created in this task | ⬜ pending |
| 4-02-02 | 02 | 2 | NOTF-01, NOTF-04 | T-04-09 | counts only for the caller's memberships; one statement | API + repository | `uv --directory backend run pytest -x -q tests/test_api/test_chats.py tests/test_repositories/test_chat_member.py tests/test_api/test_room_membership.py` | ❌ test_chat_member.py created in this task | ⬜ pending |
| 4-03-01 | 03 | 2 | PRES-01 | T-04-10, T-04-11 | snapshot lists only users sharing a chat; 401 without a session | API + policy | `uv --directory backend run pytest -x -q tests/test_api/test_presence.py tests/test_policy.py` | ❌ test_presence.py created in this task | ⬜ pending |
| 4-03-02 | 03 | 2 | PRES-05 | T-04-12 | joiner status only to the joined room | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_room_membership.py` | ✅ | ⬜ pending |
| 4-04-01 | 04 | 3 | PRES-05, NOTF-01, NOTF-03 | T-04-14 | N/A | compose smoke | `docker compose up -d --build --wait && cat scripts/ws_smoke.py \| docker compose exec -T backend python -I -` | ✅ | ⬜ pending |
| 4-04-02 | 04 | 3 | NOTF-01, NOTF-03 | T-04-13 | explain run rolled back; counts equal before and after | EXPLAIN | `cat scripts/explain_plans.py \| docker compose exec -T backend python -` with the before/after check in plan 04 | ✅ | ⬜ pending |
| 4-05-01 | 05 | 3 | PRES-01, PRES-02, UI-04 | T-04-15, T-04-16 | names render as text | vitest | `npm --prefix frontend run gen:api && npm --prefix frontend test -- src/components/RightPanel.test.tsx src/ws` | ✅ | ⬜ pending |
| 4-05-02 | 05 | 3 | PRES-01, PRES-05 | — | N/A | vitest | `npm --prefix frontend test -- src/state src/ws src/components/RightPanel.test.tsx` | ❌ presenceStore.test.ts created in this task | ⬜ pending |
| 4-06-01 | 06 | 4 | PRES-02, PRES-03, PRES-04 | T-04-17 | at most one activity frame per 5 s | vitest + human check | `npm --prefix frontend test -- src/ws` | ❌ activity.test.ts created in this task | ⬜ pending |
| 4-06-02 | 06 | 4 | UI-04, PRES-01 | T-04-18 | rows keyed by user id | vitest + human check | `npm --prefix frontend test -- src/components/RightPanel.test.tsx` | ✅ | ⬜ pending |
| 4-07-01 | 07 | 4 | NOTF-01, NOTF-04 | T-04-19 | N/A | vitest | `npm --prefix frontend test -- src/chats src/state` | ❌ unread.test.ts created in this task | ⬜ pending |
| 4-07-02 | 07 | 4 | NOTF-01, NOTF-03 | T-04-19 | N/A | vitest | `npm --prefix frontend test -- src/ws src/chats src/pages/ChatPage.test.tsx` | ✅ | ⬜ pending |
| 4-08-01 | 08 | 5 | NOTF-03 | T-04-20 | read sent only past the cursor | vitest + human check | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/chats src/ws` | ✅ | ⬜ pending |
| 4-09-01 | 09 | 5 | NOTF-01 | T-04-21 | names render as text | vitest | `npm --prefix frontend test -- src/components/Sidebar.test.tsx` | ✅ | ⬜ pending |
| 4-09-02 | 09 | 5 | NOTF-04 | T-04-22 | title holds only a number and "Chat" | vitest + human check | `npm --prefix frontend test -- src/components/AppLayout.test.tsx src/components/RightPanel.test.tsx` | ❌ AppLayout.test.tsx created in this task | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements: pytest with the testcontainers `db` fixture, the `ws_connect` socket fixture (with `ws_module.SessionLocal` already patched to the test session), vitest with `FakeWebSocket`, `renderAt`, `jsonResponse` and `VirtuosoMockContext` are in place from Phases 1 to 3. New test files (`backend/tests/test_realtime/test_activity.py`, `test_presence.py`, `test_read.py`, `backend/tests/test_core/test_lifespan.py`, `backend/tests/test_services/test_chat.py`, `backend/tests/test_repositories/test_chat_member.py`, `backend/tests/test_api/test_presence.py`, `frontend/src/state/presenceStore.test.ts`, `frontend/src/ws/activity.test.ts`, `frontend/src/chats/unread.test.ts`, `frontend/src/components/AppLayout.test.tsx`) are written by the task that needs them, test first; no task depends on a file another task has not created. Playwright is not installed (RESEARCH Environment Availability), so two-tab browser behaviour is checked by hand.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Two tabs: online while either is used, AFK after more than 1 min idle in both, offline after both close, each within 2 s; reload without flicker; dead network offline after 21-41 s | PRES-02, PRES-03, PRES-04, PRES-05 (SC2, SC3, D-06) | real browser timers, tab visibility and network loss | Plan 06 Task 1 human check |
| Right panel layout, markers and live re-sorting | UI-04 (SC1, D-09 to D-13) | layout of the virtualised list in a real browser | Plan 06 Task 2 human check |
| Open visible chat never collects a count; hidden tab keeps messages unread until shown | NOTF-03 (D-15, D-16) | page visibility in real browsers | Plan 08 Task 1 human check |
| Sidebar "(3)" and title "(3) Chat" in two tabs, cleared together on open, title drops a left room | NOTF-01, NOTF-04 (SC4, D-23, D-24) | cross-tab behaviour on the live stack | Plan 09 Task 2 human check |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (none)
- [x] No watch-mode flags (`vitest run`, `pytest -x -q`)
- [ ] Feedback latency < 4s (quick runs take ~5-20 s because of the Postgres container start)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
