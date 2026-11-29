---
phase: "10"
slug: "federation-load-test-admin-screens-and-bridge"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-11-29"
---

# Phase 10 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0. Frontend: vitest 5.1.2 + @testing-library/react 16.3.3. Load-test report: standard-library unittest in xmpp/client. Stack: xmpp-smoke and loadtest compose services |
| **Config file** | `backend/pyproject.toml`, `frontend/vite.config.ts` |
| **Quick run command** | `uv --directory backend run pytest -x -q <touched test files> && uv --directory backend run ruff check . && uv --directory backend run mypy app` |
| **Full suite command** | `uv --directory backend run pytest -q && npm --prefix frontend test && docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke && docker compose run --rm loadtest` |
| **Estimated runtime** | quick: under 60 s; full with stack: several minutes |

---

## Sampling Rate

- **After every task commit:** the task's own `<automated>` command
- **After every plan wave:** backend and frontend suites
- **Before `/gsd-verify-work`:** the full suite above green (plan 10-08 Task 2 records it before the bridge box opens)
- **Max feedback latency:** 60 s for unit and API tests; stack checks run once per task

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 10-01-01 | 01 | 1 | XMPP-05 | — | user confirms D-05, D-16, D-21, D-01, D-13, D-24 and the K029 exception for the archive aggregate (Seq Scan and row estimates more than 10x off) | checkpoint | MISSING — checkpoint before any change, nothing to run | n/a | ⬜ pending |
| 10-01-02 | 01 | 1 | XMPP-05 | T-10-01, T-10-02 | only the peer federates; A keeps 403 on register; both servers accept s2s on an internal 5269 ejabberd_s2s_in listener; B's c2s on host port ${XMPP_B_C2S_PORT:-5223} (D-03); B has no depends_on and its own ejabberd-b-data volume (D-01) | stack | compose config JSON assertion on ejabberd-b (no depends_on, ejabberd-b-data at /opt/ejabberd/database) + `docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke` + port checks (ejabberd-b 5222 maps to ${XMPP_B_C2S_PORT:-5223}; 5269 on both servers and ejabberd-b 5281 unpublished) | ❌ W0 (federation() created in task) | ⬜ pending |
| 10-01-03 | 01 | 1 | XMPP-05 | T-10-01 | outbound message to a non-peer domain refused by A and by B (inbound refusal untested: no third server); XEP-0191 domain block | stack | `docker compose run --rm --build xmpp-smoke` + A register 403 heredoc | ❌ W0 | ⬜ pending |
| 10-02-01 | 02 | 2 | XMPP-09 | T-10-04, T-10-05 | archive on A only; clients cannot switch it off | stack | smoke + `psql` archive row counts | ❌ W0 | ⬜ pending |
| 10-02-02 | 02 | 2 | XMPP-09 | T-10-06 | Alembic ignores ejabberd tables | migration | `uv --directory backend run pytest -x -q tests/test_migrations.py` + `docker compose exec -T backend alembic check` | ✅ extend | ⬜ pending |
| 10-03-01 | 03 | 3 | XMPP-07 | — | is_admin false by default, exposed on /users/me | service/API | `uv --directory backend run pytest -x -q tests/test_services/test_auth.py tests/test_migrations.py tests/test_api/test_users.py` | ✅ extend | ⬜ pending |
| 10-03-02 | 03 | 3 | XMPP-07 | T-10-07, T-10-08 | seed creates once, never updates (a changed ADMIN_EMAIL and ADMIN_PASSWORD leave the row as it was), conflicts only warn | service | `uv --directory backend run pytest -x -q tests/test_services/test_auth.py tests/test_core/test_lifespan.py tests/test_seed.py` + admin login curl | ✅ extend | ⬜ pending |
| 10-04-01 | 04 | 4 | XMPP-09 | T-10-10 | archive removed on account deletion | API | `uv --directory backend run pytest -x -q tests/test_services/test_xmpp_client.py tests/test_api/test_xmpp_sessions.py tests/test_services/test_account_deletion.py` | ✅ extend | ⬜ pending |
| 10-04-02 | 04 | 4 | XMPP-08 | T-10-09 | read-only admin API commands permitted | unit + stack | `uv --directory backend run pytest -x -q tests/test_services/test_xmpp_client.py` + backend container call | ✅ extend | ⬜ pending |
| 10-05-01 | 05 | 5 | XMPP-08 | T-10-11 | 401/403/200/503 on connections | API | `uv --directory backend run pytest -x -q tests/test_api/test_admin.py tests/test_openapi.py` | ❌ W0 (created in task) | ⬜ pending |
| 10-05-02 | 05 | 5 | XMPP-09 | T-10-12, T-10-13 | counts per domain/direction/window; bound vhost; K029 plan recorded (Batches 1, no temp, under 500 ms; every node's estimate and actual recorded, a ratio above 10x only under the 10-01 K029 answer) | repository + API + stack | `uv --directory backend run pytest -x -q tests/test_api/test_admin.py tests/test_repositories/test_xmpp_archive.py` + `docker compose run --rm --build xmpp-smoke` (creates the federation traffic) + curl as admin | ❌ W0 (created in task) | ⬜ pending |
| 10-06-01 | 06 | 6 | XMPP-08 | T-10-15 | Admin item only for admin; Not allowed | component | `npm --prefix frontend test -- AdminPage AppLayout && npm --prefix frontend run lint && npm --prefix frontend run build` | ❌ W0 (created in task) | ⬜ pending |
| 10-06-02 | 06 | 6 | XMPP-08, XMPP-09 | T-10-14 | tabs, empty states, banner over last data | component | `npm --prefix frontend test -- AdminPage` | ❌ W0 | ⬜ pending |
| 10-07-01 | 07 | 5 | XMPP-06 | T-10-16, T-10-17, T-10-18 | one command, 50+50, exit code = result; loadtest depends_on ejabberd and ejabberd-b service_healthy plus loadtest-accounts completed (D-09); summarize and report built here | service + stack | `uv --directory backend run pytest -x -q tests/test_loadtest_accounts.py tests/test_seed.py` + compose config JSON depends_on assertion + `docker compose run --rm --build loadtest` | ❌ W0 (created in task) | ⬜ pending |
| 10-07-02 | 07 | 5 | XMPP-06 | T-10-18 | late message counts as lost; nearest-rank percentiles; report() returns 1 on any failed login, lost message or sent other than clients x messages (sent 0, 490 of 500) | unit | `uv --directory xmpp/client run python -m unittest discover -s tests -v` | ❌ W0 (created in task) | ⬜ pending |
| 10-08-01 | 08 | 7 | XMPP-05, XMPP-06, XMPP-07, XMPP-11 | T-10-19 | README rows and support table; web rooms not bridged (D-25); XMPP-04 narrowed | docs | grep chain over README.md and REQUIREMENTS.md | ✅ | ⬜ pending |
| 10-08-02 | 08 | 7 | all | — | criteria 1 to 4 on one run; admin 200 with data, non-admin 403 | full gate | backend + frontend suites, smoke, loadtest, admin curl checks | ✅ | ⬜ pending |
| 10-09-01 | 09 | 8 | XMPP-11 | T-10-SC | slixmpp identity before backend install | checkpoint | MISSING — checkpoint before any change, nothing to run | n/a | ⬜ pending |
| 10-09-02 | 09 | 8 | XMPP-11 | T-10-20, T-10-21 | spike; Jabber to web dialog through xmpp_inbound; gateway module imports no service module (cycle guard) | stack | `uv --directory backend lock --check` + gateway import guard grep + smoke bridge step | ❌ W0 (bridge branch) | ⬜ pending |
| 10-10-01 | 10 | 9 | XMPP-11 | T-10-23 | web to Jabber from author@gw; replies, edits, deletes not sent; no call on a refused (403) or rolled-back (409) send; never to the author or gw; message.py imports xmpp_bridge at module top with no cycle | service + stack | `uv --directory backend run python -c 'import app.services.message, app.services.xmpp_inbound, app.services.xmpp_gateway'` + `uv --directory backend run pytest -x -q tests/test_services/test_xmpp_gateway.py ...` + smoke | ❌ W0 (bridge branch) | ⬜ pending |
| 10-10-02 | 10 | 9 | XMPP-11 | T-10-22, T-10-23 | D-28 refusals store nothing; smoke: b refused after a unfriends b; reconnect after restart (second run with fresh users) | unit + stack | `uv --directory backend run pytest -x -q tests/test_services/test_xmpp_inbound.py tests/test_services/test_xmpp_gateway.py` + smoke twice around `docker compose restart ejabberd` | ❌ W0 (bridge branch) | ⬜ pending |
| 10-11-01 | 11 | 10 | XMPP-11 | — | hand check with a real Jabber client | manual | MISSING — human checkpoint | n/a | ⬜ pending |
| 10-11-02 | 11 | 10 | XMPP-11 | T-10-24 | ship merges, drop leaves nothing | stack | smoke + loadtest on the base branch | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements. New test files (`test_admin.py`, `test_xmpp_archive.py`, `test_loadtest_accounts.py`, `xmpp/client/tests/test_loadtest.py`, `AdminPage.test.tsx`, `test_xmpp_gateway.py`, `test_xmpp_inbound.py`) are written first inside their own tasks.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| A real Jabber client on host port 5222 and another on 5223 exchange messages | XMPP-05 | reviewer experience with Gajim or Profanity and B's self-signed certificate | README Jabber "Second server": create a B account with ejabberdctl, log in on both, send both ways |
| Admin screens show live data and refresh | XMPP-08, XMPP-09 | visual check of the tabs and the banner | sign in as admin@chat.test, open Admin, run the load test, watch counts change; stop ejabberd and see the banner |
| Bridge with a real Jabber client | XMPP-11 | D-30 requires one hand check | plan 10-11 Task 1 steps |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
