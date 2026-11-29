---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 04
subsystem: xmpp
tags: [ejabberd, admin-api, mam, account-deletion, fastapi]
requires:
  - phase: 10-02
    provides: server A archive (mod_mam)
  - phase: 10-03
    provides: site admin seed
provides:
  - XmppClient.connected_users_info, incoming_s2s_number, outgoing_s2s_number, remove_mam_for_user
  - XMPP_PEER_DOMAIN setting
  - archive removal after account deletion
affects: [10-05, 10-06, admin dashboard]
actuals:
  tokens: 4500
  tasks: 2
  commits: 2
plan_head_before: 3c58c2576e6550ec1e6acb56640da4678bc9f91f
plan_head_after: 81bd82c204e2329a9c0ba9e224f98e19637c9579
tech-stack:
  added: []
  patterns: [admin-API read returns empty or zero when client disabled]
key-files:
  created: []
  modified:
    - backend/app/services/xmpp_client.py
    - backend/app/services/user.py
    - backend/app/core/config.py
    - xmpp/ejabberd/ejabberd.yml
    - backend/tests/test_services/test_xmpp_client.py
    - backend/tests/test_api/test_xmpp_sessions.py
key-decisions:
  - "Archive removal is its own after-commit call next to unregister, so a failure never fails the deletion"
  - "The backend permission group gains only the four named commands; no s2s control command"
requirements-completed: [XMPP-08, XMPP-09]
coverage:
  - id: D1
    description: "Account deletion removes the user's archive rows after the commit, tolerating failure"
    requirement: XMPP-09
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_xmpp_sessions.py#test_deleting_the_account_unregisters_and_drops_other_users_roster_items"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_xmpp_sessions.py#test_a_failed_archive_removal_does_not_fail_the_deletion_or_skip_the_roster_cleanup"
        status: pass
    human_judgment: false
  - id: D2
    description: "Backend reads connected users and s2s link counts from ejabberd A; unreachable API raises XmppUnavailable"
    requirement: XMPP-08
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_client.py#test_admin_reads_raise_xmpp_unavailable"
        status: pass
      - kind: integration
        ref: "docker compose exec backend: the four calls answer without XmppUnavailable"
        status: pass
    human_judgment: false
duration: 2min
completed: 2026-11-30
status: complete
---

# Phase 10 Plan 04: Admin API Reads and Archive Cleanup Summary

**Four XmppClient methods (connected_users_info, incoming/outgoing_s2s_number, remove_mam_for_user), their ejabberd A permissions, XMPP_PEER_DOMAIN, and archive removal after account deletion.**

## Accomplishments
- `delete_account` calls `remove_mam_for_user` after `unregister`, after the commit; a failure is logged and skipped.
- Backend permission group on ejabberd A allows exactly the three reads plus `remove_mam_for_user`.
- Reads answer `[]` / `0` when the client is disabled and raise `XmppUnavailable` on 500 or transport errors.
- Stack check: after rebuild, the four calls from the backend container answered `[] 0 0 None` with no 403.

## Task Commits
1. **Task 1: Account deletion removes archive rows** - `fdc632a` (feat)
2. **Task 2: Live connections and s2s counts** - `81bd82c` (feat)

## Deviations from Plan

None - plan executed exactly as written. Commit messages carry no AI-attribution trailer (global K026 over the dispatch reminder).

## Issues Encountered
None

## Known Stubs
None

## Next Phase Readiness
Data source for the connection dashboard exists; `XMPP_PEER_DOMAIN` is ready for the dashboard endpoint.

## Self-Check: PASSED
- Files and commits `fdc632a`, `81bd82c` verified; ruff, mypy, 88 targeted tests pass; acceptance greps 1/2/4/1/0 as expected.
