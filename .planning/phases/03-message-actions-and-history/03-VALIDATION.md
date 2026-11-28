---
phase: "3"
slug: "message-actions-and-history"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-28"
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (backend, real postgres:18-alpine); vitest 5.1.2 + Testing Library 16.3.3 + jsdom 31.0.1 (frontend) |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`); `frontend/vite.config.ts` (`test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"] }`) |
| **Quick run command** | `uv --directory backend run pytest -x -q <touched test files>` / `npm --prefix frontend test -- <touched test files>` |
| **Full suite command** | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app` and `npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |
| **Estimated runtime** | quick runs ~5-20 s (the backend session starts one Postgres container); full suites ~1-2 min; compose checks (plan 07) several minutes with an image build |

---

## Sampling Rate

- **After every task commit:** the task's own `<automated>` command (quick run of the touched area plus lint/type check)
- **After every plan wave:** both full suite commands
- **Before `/gsd-verify-work`:** both full suites green, plan 07's ws smoke and EXPLAIN check green, and the human checks below done
- **Max feedback latency:** ~20 s for a quick run (container start dominates); compose checks are per-plan, not per-task

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 3-01-01 | 01 | 1 | MSG-03 | T-03-01, T-03-02 | reply quotes only its own chat; deleted original yields reply_to null | API + WS | `uv --directory backend run pytest -x -q tests/test_realtime/test_ws.py tests/test_api/test_messages.py tests/test_migrations.py` | ✅ | ⬜ pending |
| 3-01-02 | 01 | 1 | MSG-03 | T-03-03 | reply_to_seq outside 1..last_seq refused with no side effect; DB CHECK | unit + API + repository | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py tests/test_schemas/test_message.py tests/test_repositories/test_message.py` | ❌ created in this task | ⬜ pending |
| 3-02-01 | 02 | 1 | MSG-11 | T-03-04..07 | typing relayed only to other members who share the chat, throttled, never stored | WS | `uv --directory backend run pytest -x -q tests/test_realtime` | ❌ created in this task | ⬜ pending |
| 3-02-02 | 02 | 1 | MSG-11 | — | N/A | OpenAPI | `uv --directory backend run pytest -x -q tests/test_openapi.py` | ✅ | ⬜ pending |
| 3-03-01 | 03 | 1 | MSG-07 | T-03-08 | one older-page request in flight | vitest | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx` | ✅ | ⬜ pending |
| 3-03-02 | 03 | 1 | UI-05 | — | N/A | vitest + human check | `npm --prefix frontend test -- src/ws/events.test.ts src/pages/ChatPage.test.tsx` | ✅ | ⬜ pending |
| 3-04-01 | 04 | 2 | MSG-04 | T-03-09..11, T-03-13 | author-only edit; 403 before 404 for non-members | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py tests/test_openapi.py tests/test_realtime` | ✅ | ⬜ pending |
| 3-04-02 | 04 | 2 | MSG-05 | T-03-09..11 | author-only delete; one path, one event | API | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py tests/test_openapi.py` | ✅ | ⬜ pending |
| 3-04-03 | 04 | 2 | MSG-05 | T-03-12 | edit/delete race ends in 404, never 500 | service (committed rows) | `uv --directory backend run pytest -x -q tests/test_services/test_message.py` | ✅ | ⬜ pending |
| 3-05-01 | 05 | 2 | MSG-03 | T-03-14 | quotes render as text | vitest | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/ws` | ✅ | ⬜ pending |
| 3-05-02 | 05 | 2 | MSG-04 | T-03-14 | markup in snippets renders literally | vitest | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx` | ✅ | ⬜ pending |
| 3-06-01 | 06 | 3 | MSG-03 | T-03-16 | labels as text | vitest | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components/Composer.test.tsx` | ✅ | ⬜ pending |
| 3-06-02 | 06 | 3 | MSG-03 | T-03-15 | server re-validates reply_to_seq | vitest | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components/Composer.test.tsx` | ✅ | ⬜ pending |
| 3-07-01 | 07 | 3 | MSG-03, MSG-04, MSG-05, MSG-11 | T-03-18 | N/A | compose smoke | `docker compose up -d --build --wait && cat scripts/ws_smoke.py | docker compose exec -T backend python -I -` | ✅ | ⬜ pending |
| 3-07-02 | 07 | 3 | MSG-07 | T-03-17 | seed always rolled back | EXPLAIN + human check | `cat scripts/explain_plans.py | docker compose exec -T backend python -` | ✅ | ⬜ pending |
| 3-08-01 | 08 | 4 | MSG-04 | T-03-20 | edited text renders as text | vitest | `npm --prefix frontend test -- src/ws/events.test.ts` | ✅ | ⬜ pending |
| 3-08-02 | 08 | 4 | MSG-04 | T-03-19 | menu is display only; server refuses | vitest + human check | `npm --prefix frontend test -- src/components/Composer.test.tsx src/pages/ChatPage.test.tsx` | ✅ | ⬜ pending |
| 3-09-01 | 09 | 5 | MSG-05 | T-03-21 | deleted seq never returns | vitest | `npm --prefix frontend test -- src/ws/events.test.ts` | ✅ | ⬜ pending |
| 3-09-02 | 09 | 5 | MSG-05 | T-03-22 | menu is display only; server refuses | vitest | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components/RightPanel.test.tsx` | ✅ | ⬜ pending |
| 3-09-03 | 09 | 5 | UI-05 | — | N/A | full vitest + human check | `npm --prefix frontend test` | ✅ | ⬜ pending |
| 3-10-01 | 10 | 6 | MSG-11 | T-03-23 | names render as text | vitest | `npm --prefix frontend test -- src/components/TypingLine.test.tsx src/ws/events.test.ts src/pages/ChatPage.test.tsx` | ❌ created in this task | ⬜ pending |
| 3-10-02 | 10 | 6 | MSG-11 | T-03-24 | client throttle 3 s | vitest + human check | `npm --prefix frontend test -- src/ws/socket.test.ts src/components/Composer.test.tsx` | ✅ | ⬜ pending |
| 3-11-01 | 11 | 7 | MSG-04, MSG-05 | T-03-25 | late page never resurrects a delete | vitest | `npm --prefix frontend test -- src/chats/messages.test.ts` | ❌ created in this task | ⬜ pending |
| 3-11-02 | 11 | 7 | UI-05 | T-03-26 | re-read one request at a time | full vitest + human check | `npm --prefix frontend test` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements: pytest with the testcontainers `db` fixture, the `ws_connect` socket fixture, vitest with `VirtuosoMockContext` and `FakeWebSocket` are in place from Phases 1 and 2. New test files (`backend/tests/test_schemas/test_message.py`, `backend/tests/test_repositories/test_message.py`, `backend/tests/test_realtime/test_typing.py`, `frontend/src/components/TypingLine.test.tsx`, `frontend/src/chats/messages.test.ts`) are written by the task that needs them, test first; no task depends on a file another task has not created.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| View does not move while scrolled up on new messages; follows at the bottom; own send scrolls; pill counts and jumps | UI-05 (D-31..D-33) | jsdom has no layout; react-virtuoso scroll needs a real browser (RESEARCH Pitfall 12) | Plan 03 Task 2 human check |
| 10,500-message room scrolls back to its start without jumps | MSG-07 (SC3, D-30) | perceived smoothness on real data | Plan 07 Task 2 human check (SQL seed of a room named long-history) |
| Edit shows in two windows with "(edited)"; draft restored | MSG-04 | cross-window behaviour on the live stack | Plan 08 Task 2 human check |
| Delete above a scrolled-up reader does not move their rows | MSG-05, UI-05 | anchor restore needs real layout | Plan 09 Task 3 human check |
| Typing line in another window, none in own tabs, clears after 6 s | MSG-11 | timing across real sockets | Plan 10 Task 2 human check |
| Reconnect shows missed edits and deletes without moving the view or showing a pill | MSG-04, MSG-05, UI-05 (D-08) | needs a real disconnect | Plan 11 Task 2 human check |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (none)
- [x] No watch-mode flags (`vitest run`, `pytest -x -q`)
- [ ] Feedback latency < 3s (quick runs take ~5-20 s because of the Postgres container start)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
