---
phase: 09-jabber-client-access
plan: 06
subsystem: backend
tags: [xmpp, ejabberd, roster, friends, bans, smoke]
requires:
  - phase: 09-jabber-client-access
    provides: "xmpp_client.delete_roster_item, xmpp_calls fixture and the friends-only filter (plans 04 and 05)"
provides:
  - "Remove friend deletes both roster items after the commit"
  - "Every ban deletes both roster items after the commit, friends or not; unban makes no ejabberd call"
  - "smoke ban checks: four stanza kinds in each direction, two forged errors, rosters after the ban"
affects: [09-07, 09-08, 09-09, 09-10]
actuals:
  tokens: 3306
  tasks: 2
  commits: 2
plan_head_before: d05831d5d5abf016e57237573a686b0302309394
plan_head_after: df07477f0fae037d6744cdfeecabad7c15aac7f5
tech-stack:
  added: []
  patterns:
    - "one run_after_commit per ejabberd call so a failing call never skips the next"
key-files:
  created: []
  modified:
    - backend/app/services/friendship.py
    - backend/app/services/user_ban.py
    - backend/tests/test_services/test_friendship.py
    - backend/tests/test_services/test_user_ban.py
    - xmpp/client/chat_xmpp/smoke.py
key-decisions:
  - "A ban deletes the roster pair on every ban, not only when a friendship existed, so an item left by a failed earlier sync cannot outlive the ban"
requirements-completed: [XMPP-04]
duration: 9min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "Removing a friend deletes both roster items after the commit; a failing first call lets the second run and DELETE answers 204"
    requirement: XMPP-04
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_friendship.py"
        status: pass
    human_judgment: false
  - id: D2
    description: "A ban deletes both roster items for friends and non-friends alike, answers 201 with ejabberd down, and unban makes no call"
    requirement: XMPP-04
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_user_ban.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "After a web ban neither direction delivers a message, chat state, presence or subscribe, forged type=error stanzas do not reach the banner, and neither roster lists the other"
    requirement: XMPP-04
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: ban checks"
        status: pass
    human_judgment: false
---

# Phase 9 Plan 06: Unfriend and ban end the Jabber contact Summary

**Remove friend and Ban user now delete the pair's ejabberd roster items after their commits, and the smoke shows a ban cutting messages, typing, presence, subscriptions and forged error stanzas in both directions.**

## Performance

- **Duration:** 9 min
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- `remove_write_step` reads both usernames before the commit and runs one `run_after_commit` per roster direction.
- `ban_write_step` does the same on every ban; unban stays without ejabberd calls (D-22).
- Service tests cover the call order, a failing first call, 204 and 201 with ejabberd down, the never-friends ban and the silent unban. Mutation proof (K020): dropping one delete, merging both calls into one `run_after_commit`, moving the ban deletes behind the friendship branch and adding a call to unban each fail the named tests.
- Smoke: `bans` signs a and b in as friends, bans through `POST /api/v1/user-bans/` (201), then checks four stanza kinds each way, forged error presence and message, and fresh-login rosters. `docker compose run --rm xmpp-smoke` exits 0.
- Backend: 948 passed before the final import cleanup; ruff, ruff format and mypy clean; the touched test files pass after it.

## Task Commits

1. **Task 1: Remove friend deletes the roster pair** - `7d2ff47` (feat)
2. **Task 2: Ban deletes the roster pair, smoke ban checks** - `df07477` (feat)

Other sessions committed on this branch between the two (Phase 8 docs), so `plan_head_before..plan_head_after` spans 5 commits of which 2 are this plan's.

## Decisions Made
- Ban deletes the pair unconditionally (plan decision); one idempotent call per direction.
- The forged-error check uses the friend-time session of a, so the full JID b learned while friends is the live resource.
- Bounces to the sender (policy-violation errors) are drained after each direction, so the recipient check sees only what the filter lets through.

## Deviations from Plan

**1. [Rule 1 - Bug] Dead assertion "stranger j: roster unchanged" (smoke, plan 04 check)**
- **Found during:** Task 2 (known issue from plan 05)
- **Issue:** `get_roster()` plus `roster["roster"]["items"]` is empty after the login fetch, so `b_bare not in listed` passed whatever the roster held. Reading `client_roster` through `roster_subscriptions` on the same session was not enough either: `update_roster` adds the refused contact to slixmpp's local roster, so the check then failed on a correct server.
- **Fix:** the check keeps its name and reads the roster through `roster_subscriptions` after a fresh login (`accepted("recipient signs in for the roster check", ...)`), so it reflects the server only.
- **Proof:** with the assertion mutated to `a_bare not in listed` (a's own JID, always in the roster) the smoke failed with `FAIL stranger j: roster unchanged: {'x1795954779a@a.chat.test': 'none'}`; restored, the smoke passes. The same run showed the server roster holds only a's own JID, so the real check is satisfiable and falsifiable.
- **Files modified:** xmpp/client/chat_xmpp/smoke.py
- **Commit:** df07477

**Total deviations:** 1 auto-fixed (1 bug), plus one extra named smoke step (the fresh login). **Impact:** none on plan scope.

## Issues Encountered
- First smoke run failed at "ban a to b: message not delivered": the server's policy-violation bounce to b's own earlier message sat in b's queue and matched the recipient check. Fixed by draining the sender's queues after each direction.
- Smoke tail before the failure line looks like success because stderr and stdout interleave; grep for FAIL.

## Known Stubs

None.

## Threat Flags

None. The only new surface is the outbound roster delete already named in T-09-26 to T-09-28.

## Next Phase Readiness
Plans 07 to 09 build on `xmpp_client`. Unban leaves the pair out of each other's roster until a new friendship (Phase 7 D-37).

## Self-Check: PASSED
- Files modified are present; commits `7d2ff47`, `df07477` in HEAD ancestry
- `grep -c 'xmpp_client.delete_roster_item'`: friendship.py 2, user_ban.py 2
- `grep -c delete_rosteritem`: test_friendship.py 1; test_user_ban.py 0 literal because it imports the shared `delete_call` helper from test_friendship.py (K010) and asserts on it in four tests, so the grep proxy is not met but its intent is
- `grep -c user-bans` smoke.py at least 1
