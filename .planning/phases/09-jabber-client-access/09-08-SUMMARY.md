---
phase: 09-jabber-client-access
plan: 08
subsystem: backend
tags: [xmpp, ejabberd, password-reset, account-deletion, roster]
requires:
  - phase: 09-jabber-client-access
    provides: "xmpp_client.kick, unregister, list_roster_items, delete_roster_item and the xmpp_calls fixture (plan 05)"
  - phase: 08-account-deletion-and-release-readiness
    provides: "UserService.delete_account with after-commit work"
provides:
  - "A password reset kicks the user's live Jabber connections after the commit"
  - "Account deletion unregisters the user in ejabberd and deletes other local users' roster items pointing to it"
  - "Tests proving change, sign out and ending a web session make no ejabberd call"
affects: [09-09, 09-10]
actuals:
  tokens: 4100
  tasks: 2
  commits: 4
plan_head_before: eb8d036d59b38bacf74a79dc5d5e412ffe2ab28a
plan_head_after: 6e41ae30e2b3aa18acab1313b0e5034a4c03c8f6
tech-stack:
  added: []
  patterns:
    - "one run_after_commit per ejabberd call so a failing call never skips the next"
key-files:
  created:
    - backend/tests/test_api/test_xmpp_sessions.py
  modified:
    - backend/app/services/auth.py
    - backend/app/services/user.py
key-decisions:
  - "unregister is called from delete_account only; a reset uses kick_user because the account stays"
  - "Reverse roster cleanup filters owners by the XMPP domain suffix taken from xmpp_client.domain, the domain the client already sends"
requirements-completed: [XMPP-01]
duration: 3min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "A reset commit is followed by kick_user for the user; a failing kick still answers 204 and the new password signs in"
    requirement: XMPP-01
    verification:
      - kind: unit
        ref: "backend/tests/test_api/test_xmpp_sessions.py#test_reset_kicks_the_user_from_jabber"
        status: pass
    human_judgment: false
  - id: D2
    description: "A password change, Sign out and ending another web session make no ejabberd call"
    requirement: XMPP-01
    verification:
      - kind: unit
        ref: "backend/tests/test_api/test_xmpp_sessions.py#test_web_session_actions_leave_jabber_connections_alone"
        status: pass
    human_judgment: false
  - id: D3
    description: "Account deletion answers 204 and runs unregister, then process_rosteritems, then delete_rosteritem for each local owner; foreign-domain owners are skipped; failures never fail the request"
    requirement: XMPP-01
    verification:
      - kind: unit
        ref: "backend/tests/test_api/test_xmpp_sessions.py#test_deleting_the_account_unregisters_and_drops_other_users_roster_items"
        status: pass
    human_judgment: false
---

# Phase 09 Plan 08: Reset and deletion reach Jabber Summary

**A password reset kicks the user's Jabber sessions with kick_user, and account deletion unregisters the user in ejabberd and deletes other local users' roster items for it, all after commit and fail-soft.**

## Performance

- **Duration:** 3 min
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- `confirm_password_reset` reads the username before the commit and runs `xmpp_client.kick` after the hub close.
- `delete_account` reads the username before the commit and, after Phase 8's steps, runs `unregister` and then lists `process_rosteritems` with `contacts=<username>@<domain>`, deleting each local owner's item with `delete_rosteritem`.
- `test_xmpp_sessions.py` covers the reset kick, a failed kick, the three web-session actions making no call, deletion call order, the foreign-domain filter, a failed unregister, every call failing, and a wrong password making no call.

## Task Commits

1. **Task 1: reset kicks, change and web logouts do not** - `64fc32c` (test), `82dcda9` (feat)
2. **Task 2: deletion unregisters and drops reverse roster items** - `c7b69ef` (test), `6e41ae3` (feat)

`git rev-list --count` over the ledger range reads 5 because another session committed `689b690` (Phase 8 UAT) inside it; the plan's own commits are the four above.

## Files Created/Modified
- `backend/app/services/auth.py` - kick after reset commit
- `backend/app/services/user.py` - unregister and reverse roster cleanup in delete_account
- `backend/tests/test_api/test_xmpp_sessions.py` - API tests for all of the above

## Decisions Made
- D-11 outcome quoted from the 08-03 SUMMARY: `D-11 outcome: retire`. The applicable threat row is T-09-36: the usernames registry refuses the deleted name with 409, so the after-commit unregister and reverse cleanup cannot reach a live account. T-09-44 (the free case) does not apply.
- No username lookup before the calls, so no registration can land between a lookup and the call.
- Domain suffix comes from `xmpp_client.domain` (set from `XMPP_DOMAIN`), not a second read of settings.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. Verification: full backend suite 958 passed, ruff check and format clean, mypy clean, `unregister` named in one app module, `xmpp_client` absent from `services/session.py`.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
Plan 09's reconcile restores any roster item removed in error; plan 03's live smoke already owns the old-password-refused check after a web change.

## Self-Check: PASSED
