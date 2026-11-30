---
phase: 10
fixed_at: 2026-11-30T07:17:51.996Z
review_path: .planning/phases/10-federation-load-test-admin-screens-and-bridge/10-REVIEW.md
iteration: 1
findings_in_scope: 6
fixed: 4
skipped: 2
status: partial
---

# Phase 10: Code Review Fix Report

**Fixed at:** 2026-11-30T07:17:51.996Z
**Source review:** .planning/phases/10-federation-load-test-admin-screens-and-bridge/10-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 6
- Fixed: 4
- Skipped: 2

Fixes applied inline by the orchestrator in the main checkout. Gates: targeted pytest (inbound, lifespan, migrations: 30 passed), ruff check, ruff format --check, mypy app pass; the full suites run before the verifier.

## Fixed Issues

### WR-01: `include_name` type does not match Alembic's `IncludeNameFn`

**Files modified:** `backend/migrations/env.py`
**Commit:** e0928e7
**Applied fix:** `parent_names` typed `object` (never read), `Mapping` import dropped; Pyright no longer reports the configure calls.

### WR-04: Jabber bridge ignores `XMPP_API_ENABLED`

**Files modified:** `backend/app/core/lifespan.py`, `backend/tests/test_core/test_lifespan.py`
**Commit:** 542114c
**Applied fix:** lifespan starts the bridge only when `settings.XMPP_API_ENABLED`; new test test_lifespan_leaves_the_bridge_off_when_the_xmpp_api_is_disabled.

### WR-05: Redundant policy pre-check in the inbound handler

**Files modified:** `backend/app/services/xmpp_inbound.py`
**Commit:** 33badb0
**Applied fix:** pre-check reduced to `dialog is None`; bans, ended friendships and frozen dialogs now refuse through `message_service.send`'s 403, mapped to the same policy-violation and stranger text. The stranger, ban (both ways) and frozen-dialog tests pass unchanged.

### WR-06: Inbound handler loses the message silently on any non-`HTTPException` failure

**Files modified:** `backend/app/services/xmpp_inbound.py`, `backend/tests/test_services/test_xmpp_inbound.py`
**Commit:** 33badb0
**Applied fix:** an outer `except Exception` logs with `logger.exception` and answers internal-server-error; new test test_an_unexpected_failure_in_send_answers_internal_server_error.

## Skipped Issues

### WR-02: Federation endpoint returns 500 when ejabberd's `archive` table does not exist, and the UI blames the Jabber server

**Reason:** Skipped per orchestrator triage. The shipped compose always sets XMPP_ARCHIVE=sql on ejabberd A; the table is missing only until ejabberd's first start, and the 5 s poll recovers on its own. Not worth a new error path.

### WR-03: Publicly known site-admin credentials are created on every fresh deployment with no warning

**Reason:** Skipped per orchestrator triage. Accepted risk AR-10-03 (T-10-07, T-10-19): documented default credentials for jam reviewers, overridable with ADMIN_PASSWORD; the README states both.
