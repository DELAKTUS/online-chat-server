---
phase: 10-federation-load-test-admin-screens-and-bridge
verified: 2026-11-30T07:30:00Z
status: passed
score: 5/5 roadmap success criteria verified; 1 plan-level process truth awaiting a human decision
covered_files:
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-01-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-01-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-02-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-02-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-03-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-03-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-04-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-04-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-05-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-05-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-06-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-06-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-07-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-07-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-08-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-08-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-09-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-09-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-10-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-10-SUMMARY.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-11-PLAN.md"
  - ".planning/phases/10-federation-load-test-admin-screens-and-bridge/10-11-SUMMARY.md"
  - "README.md"
  - "backend/app/repositories/xmpp_archive.py"
  - "backend/app/services/admin.py"
  - "backend/app/services/auth.py"
  - "backend/app/services/xmpp_gateway.py"
  - "backend/app/services/xmpp_inbound.py"
  - "docker-compose.yml"
  - "frontend/src/pages/AdminPage.tsx"
  - "xmpp/client/chat_xmpp/loadtest.py"
  - "xmpp/client/chat_xmpp/smoke.py"
  - "xmpp/ejabberd/archive.yml"
  - "xmpp/ejabberd/ejabberd.yml"
covered_digest: "v4:sha256:72badde0cf93465f6cf3572c216c07930bac8cda701ef99cf105cda035633d5f"
behavior_unverified: 0
overrides_applied: 1
overrides:
  - must_have: "The bridge work runs on branch gsd/phase-10-bridge forked from the base branch after the 10-08 gate passed, and its 4-hour box starts at the branch's creation (D-29, D-31)"
    reason: "User accepted the ship on 2026-11-30: D-29 counts half a day of work; work time was about 30 min, the rest of the about 10 h wall clock was waiting for the human hand check"
    accepted_by: "Razmik Zakharyan"
    accepted_at: "2026-11-30T07:27:03.278Z"
human_verification:
  - test: "Decide whether shipping the bridge after the 4 h box is accepted"
    expected: "Either accept the orchestrator's reading (D-29 says 'half a day of work', about 30 min of work against about 10 h wall clock) and add an overrides entry, or revert merge ccd058c and set the README bridge row to 'not supported'"
    why_human: "10-09 and 10-11 PLAN truths say the 4 h box runs from branch creation (2026-11-29T20:53:03Z) and that exceeding it is a drop; the executor shipped it by orchestrator decision. Only the user can pick which reading of D-29/D-31 stands."
---

# Phase 10: Federation, Load Test, Admin Screens and Bridge Verification Report

**Phase Goal:** Two Jabber servers federate under load, a site admin watches connections and federation traffic, and web-to-Jabber messaging is attempted within a time box
**Verified:** 2026-11-30T07:30:00Z
**Status:** human_needed
**Re-verification:** No, initial verification

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Two compose servers federate, users on A and B exchange messages both ways | VERIFIED | `docker compose ps`: ejabberd and ejabberd-b healthy. Live admin API: real archive rows for b.chat.test (in 2510 / out 2510 all time), 1 outgoing s2s link up. ejabberd.yml: `s2s_access` allows only PEER, `ejabberd_s2s_in` on 5269 unpublished, dialback and bidi on; B has its own volume and host port 5223. Smoke result is the orchestrator's (XMPP SMOKE OK), not re-run by me. |
| 2 | One documented command connects 50+ clients per server, sends A to B and back, reports delivered count and speed | VERIFIED | README documents `docker compose run --rm loadtest`. `loadtest` and `loadtest-accounts` sit under profile `loadtest` (plain up starts neither); loadtest depends on loadtest-accounts `service_completed_successfully` and both ejabberds healthy. loadtest.py: 50 default clients, 10 msgs per pair each way, p50/p95/p99/max, lost after 30 s, non-zero exit on failed login, loss or short send. 9 unit tests of the report math and exit code pass in the client image. Orchestrator run: 500/500 each way, p99 62 ms and 66 ms (not re-run). |
| 3 | Site admin exists from first start via env vars with documented defaults; connection dashboard lists clients and s2s links; others refused | VERIFIED | Live: login `admin@chat.test` / `admin12345` returns is_admin true; GET /admin/xmpp/connections 200 with clients list and two s2s rows; anonymous 401; `loadtest-a-001` 403 "Only the site admin can open this page". Seed in `AuthService.ensure_site_admin` awaited in lifespan, never updates existing row. Migration 0013 adds is_admin. README Credentials lists the defaults. AdminPage at /admin, Admin link only when `me.is_admin`, Not allowed for others; 22 frontend tests pass. |
| 4 | Federation traffic stats come from real measurements | VERIFIED | Live GET /admin/xmpp/federation returned counts that match archive contents (b.chat.test 2510/2510, 502 in last hour). Source is one bound-parameter SQL aggregate over ejabberd's `archive` table plus ejabberd's incoming/outgoing s2s counts; no literal numbers anywhere in the path. 10-05 summary records EXPLAIN at 1M rows (Batches 1, 112 ms). README states what Messages out counts (includes refused attempts, e.g. the c.chat.test row). |
| 5 | Bridge works both ways, or dropped and README states level | VERIFIED (shipped), process deviation flagged | gateway component `xmpp_gateway.py`, inbound handler `xmpp_inbound.py` (refusal map, 3072-byte limit, policy via `message_service.send`), after-commit `xmpp_bridge.send_dialog_message` in `message.py`, lifespan starts it only when `XMPP_API_ENABLED`. 95 targeted backend tests pass (gateway, inbound, lifespan, admin, archive, migrations, loadtest accounts). README row "supported (personal dialogs only)" plus two-address note. User approved the hand check in 10-11. Backend log shows the gateway retried 3 times at start and then connected. See Human Verification for the time box. |

### Plan-level truths checked

| Truth | Status | Evidence |
|-------|--------|----------|
| 10-09: bridge box is 4 h from branch creation; exceeding it is a drop (D-29, D-31) | ? UNCERTAIN | Branch created 2026-11-29T20:53:03Z, shipped about 10 h later. Work time about 30 min. 10-11-SUMMARY records it as a deviation. D-29 itself says "half a day of work". Needs user decision. |
| 10-09: gateway reconnects after an ejabberd restart | VERIFIED (observed) | `reconnect_later` on `disconnected` and `connection_failed`; live backend log shows three reconnect attempts then a working bridge. No unit test drives the handler, so evidence is the live log. |
| 10-05: both admin endpoints 503 when ejabberd unreachable | VERIFIED | `XmppUnavailable` mapped to 503 in both service methods; tests in test_admin.py pass. |
| 10-02: Alembic ignores ejabberd tables | VERIFIED | `test_alembic_ignores_tables_the_models_do_not_define` passes. |
| 10-08: XMPP-04 narrowed in REQUIREMENTS.md and README | VERIFIED | REQUIREMENTS.md line 141 names b.chat.test exemption; README Interpretations repeats it. |

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| xmpp/ejabberd/ejabberd.yml, archive.yml, entrypoint.sh, Dockerfile | VERIFIED | s2s, PEER macro, stranger_exempt peer+gateway, 5347 service listener, api_permissions for the four commands |
| docker-compose.yml | VERIFIED | ejabberd-b, loadtest profile, xmpp-smoke under tools profile |
| backend admin stack (policy, schemas, service, endpoint, repository, router) | VERIFIED | wired in api.py, exercised live |
| backend/app/loadtest_accounts.py, xmpp/client/chat_xmpp/loadtest.py | VERIFIED | substantive, wired from compose |
| frontend AdminPage, AppLayout, App route, schema.d.ts | VERIFIED | wired, tests pass |
| xmpp_gateway.py, xmpp_inbound.py, message.py hook, lifespan hook | VERIFIED | module-top imports, no cycle (backend imports and tests run) |
| README.md | VERIFIED | ports, credentials, load test, admin screens, support table, limits |

### Key Links

| From | To | Status |
|------|----|--------|
| lifespan -> ensure_site_admin | WIRED |
| admin service -> policy, xmpp_client, xmpp_archive repository | WIRED (live 200/403/401) |
| AdminPage -> /api/v1/admin/xmpp/* with 5 s refetch | WIRED |
| message.py -> xmpp_bridge.send_dialog_message via run_after_commit | WIRED |
| lifespan -> xmpp_bridge.start(deliver_jabber_message) | WIRED |
| compose loadtest -> loadtest-accounts -> app.loadtest_accounts | WIRED |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Admin 200, anon 401, non-admin 403 | curl against http://localhost:8080 | 200 / 401 / 403 | PASS |
| Stats are measured | GET /admin/xmpp/federation | non-fixed counts matching archive | PASS |
| Backend phase tests | pytest on 8 phase test files | 95 passed | PASS |
| Frontend admin tests | vitest AdminPage, AppLayout | 22 passed | PASS |
| Load test report logic | unittest tests.test_loadtest in client image | 9 OK | PASS |

I did not re-run xmpp-smoke or the load test (both write state); results for those are the orchestrator's.

### Probe Execution

No `scripts/*/tests/probe-*.sh` exist and no plan declares one. SKIPPED.

### Requirements Coverage

| Requirement | Source Plans | Status | Evidence |
|-------------|--------------|--------|----------|
| XMPP-05 | 10-01, 10-08 | SATISFIED | truth 1 |
| XMPP-06 | 10-07, 10-08 | SATISFIED | truth 2 |
| XMPP-07 | 10-03, 10-08 | SATISFIED | truth 3 |
| XMPP-08 | 10-04, 10-05, 10-06 | SATISFIED | truth 3 |
| XMPP-09 | 10-02, 10-04, 10-05, 10-06 | SATISFIED | truth 4 |
| XMPP-11 | 10-08, 10-09, 10-10, 10-11 | SATISFIED, time box deviation pending | truth 5 |

REQUIREMENTS.md maps no other ID to Phase 10 (XMPP-10 is Phase 9). No orphans.

### Anti-Patterns Found

No TBD/FIXME/XXX/TODO/HACK in files changed by the phase. Open review items are 7 info findings (IN-01 to IN-07) plus two skipped warnings: WR-02 (500 if the archive table does not exist yet, recovers on the next poll) and WR-03 (known default admin credentials, accepted risk AR-10-03, documented in README). None block the goal. IN-03 is an `assert` on a post-commit path in message.py.

### Human Verification Required

#### 1. Bridge time box

**Test:** Choose between accepting the ship and reverting merge ccd058c.
**Expected:** Accept: add an `overrides:` entry for the 10-09 time-box truth. Revert: README row reads "not supported" and no bridge code stays.
**Why human:** The plan text (measured from branch creation, exceeding is a drop) and the executor's reading (work time) disagree; the user's "approve" covered the hand check, not necessarily the overrun. This looks intentional, so an override fits:

```yaml
overrides:
  - must_have: "The bridge work runs on branch gsd/phase-10-bridge and its 4-hour box starts at the branch's creation"
    reason: "D-29 counts half a day of work; work time was about 30 min, the rest was waiting for the human hand check"
    accepted_by: "{name}"
    accepted_at: "{ISO timestamp}"
```

### Gaps Summary

No gaps. Every success criterion is met in code and, where I could read-only test it, live. The only open item is the time-box judgment.

---

_Verified: 2026-11-30T07:30:00Z_
_Verifier: Claude (gsd-verifier)_
