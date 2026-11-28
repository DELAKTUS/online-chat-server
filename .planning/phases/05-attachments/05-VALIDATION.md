---
phase: "5"
slug: "attachments"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: validated
nyquist_compliant: false
wave_0_complete: true
created: "2026-11-28"
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (backend, real postgres:18-alpine); vitest 5.1.2 + Testing Library 16.3.3 + jsdom 31.0.1 (frontend); stdlib compose smoke scripts run inside the backend container (scripts/attachments_smoke.py, scripts/explain_plans.py) |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`); `frontend/vite.config.ts` (`test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"] }`) |
| **Quick run command** | `uv --directory backend run pytest -x -q <touched test files>` / `npm --prefix frontend test -- <touched test files>` |
| **Full suite command** | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app` and `npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |
| **Estimated runtime** | quick runs ~5-20 s (one Postgres container per session; the limit tests write up to 20 MiB into a temp directory); full suites ~1-2 min; compose checks (plan 06) several minutes with an image build and a down/up cycle |

---

## Sampling Rate

- **After every task commit:** the task's own `<automated>` command (quick run of the touched area plus lint and type checks)
- **After every plan wave:** both full suite commands
- **Before `/gsd-verify-work`:** both full suites green, plan 06's compose smoke (including the down/up survival check) and EXPLAIN check green, and the human checks below done
- **Max feedback latency:** ~20 s for a quick run (container start dominates); compose checks are per-plan, not per-task

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 5-01-01 | 01 | 1 | ATT-01, UI-06 | T-05-SC | packages pinned in manifests and lockfiles; nothing installed or run | lockfile grep | `grep -c 'python-multipart==0.0.34' backend/pyproject.toml && ... && uv --directory backend lock --check` (full command in plan 01) | ✅ | Passed |
| 5-01-02 | 01 | 1 | ATT-01 | T-05-SC | human confirms python-multipart 0.0.34 against the PyPI hash before any sync | checkpoint (blocking-human) | — | — | Approved in 05-01-SUMMARY.md |
| 5-02-01 | 02 | 2 | ATT-01, ATT-04, ATT-08 | T-05-03, T-05-05 | blob path is a UUID; the client name never forms the path | API + migration | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py tests/test_migrations.py tests/test_openapi.py` | ✅ | Passed |
| 5-02-02 | 02 | 2 | ATT-01 | — | non-member and unknown-chat uploads refused before any disk write | API | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py` | ✅ | Passed |
| 5-11-01 | 11 | 3 | ATT-01, ATT-04 | T-05-02 | only the sender's own unsent upload of the same chat binds, under the row lock; the uploader right is policy.can_use_upload | API | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py tests/test_api/test_messages.py tests/test_realtime/test_ws.py tests/test_migrations.py tests/test_openapi.py` | ✅ | Passed |
| 5-11-02 | 11 | 3 | ATT-07 | T-05-02 | foreign, cross-chat and repeated binds refused; DB invariants and FK actions | API + repository | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py tests/test_repositories/test_attachment.py tests/test_api/test_id_bounds.py` | ✅ | Passed |
| 5-12-01 | 12 | 4 | ATT-06, ATT-09 | T-05-01, T-05-04, T-05-06 | download asks can_read_chat per request; nosniff and hand-built filename* | API | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py tests/test_openapi.py` | ✅ | Passed |
| 5-12-02 | 12 | 4 | ATT-06 | T-05-01 | non-member 403; unknown, unsent and missing files 404; a later joiner downloads | API | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py tests/test_api/test_id_bounds.py` | ✅ | Passed |
| 5-12-03 | 12 | 4 | ATT-06, ATT-07 | T-05-11 | message delete keeps the file; uploader who left gets 403 on download, edit and delete; others keep 200 | API | `uv --directory backend run pytest -x -q tests/test_api/test_attachment_access.py tests/test_api/test_messages.py tests/test_api/test_room_membership.py` | ✅ | Passed |
| 5-03-01 | 03 | 5 | ATT-05, ATT-09 | T-05-07, T-05-08, T-05-09 | type from first bytes only; limits at the exact byte; partial files removed; names cleaned | unit | `uv --directory backend run pytest -x -q tests/test_services/test_attachment.py` | ✅ | Passed |
| 5-03-02 | 03 | 5 | ATT-04, ATT-05, ATT-09 | T-05-07, T-05-08 | 413 with the D-04 texts leaves nothing; inline only for the four raster types | API | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py tests/test_services/test_attachment.py` | ✅ | Passed |
| 5-04-01 | 04 | 5 | ATT-01, ATT-04 | T-05-10 | comment NUL and size refused with exact texts | schema + API | `uv --directory backend run pytest -x -q tests/test_schemas/test_message.py tests/test_api/test_messages.py tests/test_openapi.py` | ✅ | Passed |
| 5-04-02 | 04 | 5 | ATT-04, ATT-07 | T-05-10, T-05-11 | edit keeps the Phase 3 author policy; comment edit in one event | API | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py tests/test_schemas/test_message.py tests/test_api/test_attachment_access.py` | ✅ | Passed |
| 5-05-01 | 05 | 6 | ATT-01 | T-05-12 | only the uploader discards an unsent upload (policy.can_use_upload, 404 for anyone else); row first, blob after commit | API | `uv --directory backend run pytest -x -q tests/test_api/test_attachments.py tests/test_api/test_id_bounds.py` | ✅ | Passed |
| 5-05-02 | 05 | 6 | ATT-07, ATT-08 | T-05-13, T-05-14 | sweep never removes a sent file | service + lifespan | `uv --directory backend run pytest -x -q tests/test_services/test_attachment.py tests/test_core/test_lifespan.py` | ✅ | Passed |
| 5-06-01 | 06 | 7 | ATT-05, ATT-06, ATT-08, ATT-09 | T-05-15, T-05-16 | nginx 21m cap; headers and 403s through nginx; files survive down and up | compose smoke | `docker compose up -d --build --wait && ... python -I - run ... && docker compose down && docker compose up -d --wait && ... check ...` (full command in plan 06) | ✅ | Passed |
| 5-06-02 | 06 | 7 | ATT-09 (K029) | T-05-17 | EXPLAIN run rolled back; counts equal before and after | EXPLAIN | `cat scripts/explain_plans.py \| docker compose exec -T backend python -` with the before/after check in plan 06 | ✅ | Partial — default-cost EXPLAIN fails K029 |
| 5-13-01 | 13 | 7 | ATT-04, ATT-09 | T-05-18, T-05-19 | names and comments render as text; new-tab link with rel=noreferrer | vitest | `npm --prefix frontend run gen:api && ... && npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components` plus dist label greps (plan 13) | ✅ | Passed |
| 5-13-02 | 13 | 7 | ATT-09 | T-05-18 | only the four raster types render as an image; SVG shows as a file box | vitest | `npm --prefix frontend test -- src/components/AttachmentView.test.tsx` | ✅ | Passed |
| 5-07-01 | 07 | 8 | ATT-01, ATT-04, ATT-09, UI-06 | — | N/A | vitest + human check | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components` plus dist label greps (plan 07) | ✅ | Passed |
| 5-07-02 | 07 | 8 | ATT-01, UI-06 | — | N/A | vitest | `npm --prefix frontend test -- src/chats src/components/Composer.test.tsx` | ✅ | Passed |
| 5-08-01 | 08 | 9 | ATT-01 | — | N/A | vitest | `npm --prefix frontend test -- src/chats src/components/Composer.test.tsx` | ✅ | Passed |
| 5-08-02 | 08 | 9 | ATT-04, ATT-05 | T-05-20 | client check is convenience; server enforces | vitest | `npm --prefix frontend test -- src/chats src/components/Composer.test.tsx` plus dist label greps | ✅ | Passed |
| 5-09-01 | 09 | 10 | ATT-02 | T-05-22 | a pasted file shows in the chip before anything is sent | vitest + human check | `npm --prefix frontend test -- src/chats src/components/Composer.test.tsx` | ✅ | Passed |
| 5-09-02 | 09 | 10 | ATT-03 | T-05-21 | stray file drops never navigate the tab | vitest + human check | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx src/components/AppLayout.test.tsx` | ✅ | Passed |
| 5-10-01 | 10 | 11 | UI-06 | T-05-23 | native emoji; no third-party request | vitest + human check | `npm --prefix frontend test -- src/components/Composer.test.tsx` plus the lazy-chunk count | ✅ | Passed |
| 5-10-02 | 10 | 11 | ATT-04, ATT-07, UI-06 | — | N/A | vitest + human check | `npm --prefix frontend test` (whole suite) | ✅ | Passed |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements: pytest with the testcontainers `db` fixture and the API client fixtures, vitest with `renderAt`, `jsonResponse` and the stubbed `fetch`, and the compose smoke pattern of scripts/ws_smoke.py are in place from Phases 1 to 4. Plan 02 adds the autouse `upload_dir` fixture (UPLOAD_DIR pointed at a temp directory) and the `upload` helper fixture to backend/tests/conftest.py in its first task. New test files (`backend/tests/test_api/test_attachments.py`, `backend/tests/test_repositories/test_attachment.py`, `backend/tests/test_services/test_attachment.py`, `backend/tests/test_api/test_attachment_access.py`, `frontend/src/chats/useUpload.test.ts`, `frontend/src/components/AttachmentView.test.tsx`, `scripts/attachments_smoke.py`) are written by the task that needs them, test first; no task depends on a file another task has not created. Playwright is not installed, so native drag-and-drop, clipboard and image layout are checked by hand.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| python-multipart 0.0.34 is the genuine package (PyPI page, hash in uv.lock) | ATT-01 (supply chain) | flagged [SUS] by the legitimacy audit; never auto-approvable | Plan 01 Task 2 checkpoint |
| Image inline in a 240 px box, new tab on click; file box downloads instead of opening; list keeps its position when the chip appears | ATT-09, UI-06 (D-15, D-18, D-19) | image layout and browser download behavior; jsdom has no layout; the scroll rule rests on the react-virtuoso 4.18.24 handler cited in plan 07 (Decisions recorded), which the Task 1 precondition checks | Plan 07 Task 1 human check |
| Paste a screenshot (pasted-<time>.png), a copied file (name kept), spreadsheet cells (record the behavior) | ATT-02 (D-13, D-14, RESEARCH Pitfall 6) | OS clipboard and office apps | Plan 09 Task 1 human check |
| Drag from the desktop: overlay without flicker, drop attaches; drop on the sidebar does not open the file; no overlay in edit mode | ATT-03 (D-12, D-28) | native OS drag-and-drop | Plan 09 Task 2 human check |
| Emoji replaces the selection, caret after it, focus back; no request to another host | UI-06 (D-17) | focus and caret in a real browser; the picker is mocked in jsdom | Plan 10 Task 1 human check |
| Comment-only edit shows "(edited)" in both tabs; a pending upload sits out an edit | ATT-04, UI-06 (D-26, D-28) | live upload plus edit mode across two tabs | Plan 10 Task 2 human check |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies (the plan 01 package checkpoint is a blocking human gate by design)
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (none)
- [x] No watch-mode flags (`vitest run`, `pytest -x -q`)
- [ ] Feedback latency < 4s (quick runs take ~5-20 s because of the Postgres container start)
- [ ] Default-cost EXPLAIN meets K029.

**Approval:** pending

## Execution Evidence

- 565 backend tests and 357 frontend tests passed. Ruff, mypy, Biome and the frontend production build passed.
- Published port 8081 passed the limit, header and membership smoke checks. The test file SHA-256 matched after Compose down/up.
- At the Compose database's default `random_page_cost = 4`, the plan 06 seed produced sequential scans for the orphan lookup and two unchanged unread queries. With three attached messages in each secondary room, newest history, older history and resync also scanned messages and attachments. The three history queries took 45–58 ms on that seed. Both runs rolled back (message count, attachment count and cursor sum stayed at `64|4|0`). See [EXPLAIN harness](../../../scripts/explain_plans.py) and [plan 06](05-06-PLAN.md).
- The upload commit-acknowledgment test failed with a missing blob before `08853fb`. After the fix, the persisted row keeps readable bytes when the error propagates.
- Browser layout, clipboard, drag, emoji focus and two-tab editing checks remain in the manual verification map.

## Validation Audit 2026-11-28

| Metric | Count |
|---|---|
| Gaps found | 1 |
| Resolved | 0 |
| Escalated | 1 |
