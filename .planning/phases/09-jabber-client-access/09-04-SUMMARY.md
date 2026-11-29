---
phase: 09-jabber-client-access
plan: 04
subsystem: infra
tags: [xmpp, ejabberd, erlang, roster, friends-only, smoke]
requires:
  - phase: 09-jabber-client-access
    provides: "ejabberd for a.chat.test with extauth, the xmpp-smoke client and its Session helpers (plans 01 to 03)"
provides:
  - "mod_local_friends_only: Erlang gen_mod compiled into the ejabberd image, hooks user_receive_packet, user_send_packet, offline_message_hook and roster_in_subscription at priority 30, option enabled"
  - "compile.sh: compiles the module with the release's own Erlang"
  - "XMPP_LOCAL_FRIENDS_ONLY switch (default true) mapped by entrypoint.sh to the LOCAL_FRIENDS_ONLY, ALLOW_LOCAL_STRANGERS and ROSTER_ACCESS macros"
  - "smoke stranger checks a to k, the same-account edge and the offline path"
affects: [09-05, 09-06, 09-07, 09-08, 09-09, 09-10]
actuals:
  tokens: 3019
  tasks: 2
  commits: 2
plan_head_before: fedd08c9fdd9264786659eb59edd0c9193fcfd6f
plan_head_after: c8536da14bfccc57da88aa3f6df5c9a1e184a872
tech-stack:
  added: []
  patterns:
    - "custom ejabberd module compiled at image build with the release's own erlexec and start_clean boot"
    - "env switch mapped to file macros by the entrypoint; the module reads an enabled option because a macro cannot drop a module"
    - "negative smoke checks scan every raw stanza list of the recipient for the sender's bare JID"
key-files:
  created:
    - xmpp/ejabberd/mod_local_friends_only.erl
    - xmpp/ejabberd/compile.sh
  modified:
    - xmpp/ejabberd/Dockerfile
    - xmpp/ejabberd/ejabberd.yml
    - xmpp/ejabberd/entrypoint.sh
    - docker-compose.yml
    - xmpp/client/chat_xmpp/smoke.py
key-decisions:
  - "The filter asks only mod_roster:is_subscribed/2 inside ejabberd and never the backend (D-18)"
  - "XMPP_LOCAL_FRIENDS_ONLY=false switches the roster lock, mod_block_strangers for local senders and the custom filter together and leaves s2s and the D-19 rule alone (D-36)"
requirements-completed: [XMPP-04, XMPP-10]
duration: 9min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "A non-friend on a.chat.test cannot reach a local user by chat message, typing, directed presence, subscribe, IQ, XEP-0249 invitation, headline or forged error, and the refused sender gets policy-violation or service-unavailable"
    requirement: XMPP-04
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: stranger checks a to h, k"
        status: pass
    human_judgment: false
  - id: D2
    description: "A stranger's message to an offline user is refused and not stored; the same account's resources still reach each other"
    requirement: XMPP-04
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: stranger i, same account checks"
        status: pass
    human_judgment: false
  - id: D3
    description: "A roster set from a client is answered not-allowed and leaves the roster unchanged"
    requirement: XMPP-04
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: stranger j"
        status: pass
    human_judgment: false
  - id: D4
    description: "XMPP_LOCAL_FRIENDS_ONLY=false turns the enforcement off and the smoke then fails"
    requirement: XMPP-10
    verification:
      - kind: integration
        ref: "XMPP_LOCAL_FRIENDS_ONLY=false docker compose up -d --wait ejabberd; docker compose run --rm xmpp-smoke exits 1 at stranger a"
        status: pass
    human_judgment: false
---

# Phase 9 Plan 04: Friends-only filter for local Jabber users Summary

**Erlang module `mod_local_friends_only`, built into the ejabberd image, drops every stanza a local stranger sends (message, typing, presence, subscribe, IQ, invitation, headline, forged error), online and offline, with an env switch for server B.**

## Performance

- **Duration:** 9 min
- **Started:** 2026-11-29T11:55:00Z
- **Completed:** 2026-11-29T12:04:30Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments
- The module compiles with warnings as errors inside the image build and loads with ejabberd; the beam sits in the release `ebin`.
- The smoke registers a second user and proves every D-21 stanza kind between two strangers, the D-20 error texts, the post-directed-presence hole, the offline path, the roster-set refusal and the same-account edge.
- `XMPP_LOCAL_FRIENDS_ONLY` (compose default `true`) drives the roster lock, `mod_block_strangers` for local senders and the module through macros; any value other than `true` or `false` stops the entrypoint.

## K020 proofs

| Run | Result |
|-----|--------|
| `XMPP_LOCAL_FRIENDS_ONLY=false`, then the smoke | exit 1: `FAIL stranger a: message not delivered` (the stranger's message arrived) |
| `EJABBERD_MACRO_ROSTER_ACCESS=all` only, then the smoke | exit 1: `FAIL stranger j: roster set answered not-allowed: None` |
| Headline mutation (first `filter_packet` clause returns a headline message unchanged), image rebuilt | `FAIL stranger k: headline not delivered`, the headline from the stranger arrived |
| Module restored, rebuilt, defaults | `XMPP SMOKE OK` |

## Task Commits

1. **Task 1: Build mod_local_friends_only into the image with an enabled option** - `147b971` (feat)
2. **Task 2: No stanza from a stranger reaches a local user, online or offline, and the switch proves it** - `c8536da` (feat)

**Plan metadata:** committed with this summary (docs)

## Files Created/Modified
- `xmpp/ejabberd/mod_local_friends_only.erl` - the filter module (RESEARCH version plus the `enabled` option)
- `xmpp/ejabberd/compile.sh` - release-Erlang compile step
- `xmpp/ejabberd/Dockerfile` - copies and compiles the module as root
- `xmpp/ejabberd/ejabberd.yml` - macros `LOCAL_FRIENDS_ONLY`, `ALLOW_LOCAL_STRANGERS`, `ROSTER_ACCESS`; module entry
- `xmpp/ejabberd/entrypoint.sh` - maps the env switch to the macros
- `docker-compose.yml` - passes `XMPP_LOCAL_FRIENDS_ONLY`
- `xmpp/client/chat_xmpp/smoke.py` - stranger checks

## Decisions Made
- The refusal error stanza ejabberd sends carries no copy of the original body, so the smoke clears the sender's message list before each bounce check and matches the first `type="error"` message instead of a body token.

## Deviations from Plan

None - plan executed exactly as written.

The two switch-off proofs and the headline mutation were run as the plan describes; the first switch-off attempt did not take effect because `docker compose run` recreated ejabberd without the exported variable, so the variable was exported for the whole shell and the run repeated.

## Issues Encountered
- Repeated smoke runs hit the sign-up limiter (`ANONYMOUS_WRITE_LIMIT`); `docker compose restart backend` reset it, as the smoke's own message says.

## Known Stubs

None.

## Threat Flags

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Plan 05 onward can rely on rosters changing only through the admin API; the module blocks client-side subscription and roster writes for every local sender.
- Server B (Phase 10) runs the same image with `XMPP_LOCAL_FRIENDS_ONLY=false`.

## Self-Check: PASSED

- `xmpp/ejabberd/mod_local_friends_only.erl`, `xmpp/ejabberd/compile.sh`: found
- commits `147b971` and `c8536da`: found on HEAD
- `docker compose run --rm xmpp-smoke`: `XMPP SMOKE OK`; ruff check clean
