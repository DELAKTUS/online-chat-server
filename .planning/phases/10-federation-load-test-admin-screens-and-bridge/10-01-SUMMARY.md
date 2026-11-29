---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 01
subsystem: xmpp
tags: [ejabberd, xmpp, s2s, dialback, federation, docker-compose, slixmpp]

requires:
  - phase: 09-jabber-login-and-chat
    provides: ejabberd derived image with extauth, friends-only module and the xmpp-smoke client
provides:
  - second ejabberd server ejabberd-b for b.chat.test, started by plain docker compose up
  - peer-only server-to-server federation with dialback between a.chat.test and b.chat.test
  - B account registration through the register API that only B allows
  - smoke checks for both directions, non-peer refusal and the XEP-0191 domain block
affects: [10-05 statistics, 10-07 load test, 10-08 XMPP-04 narrowing, 10-09 bridge]

actuals:
  tokens: 2509
  tasks: 3
  commits: 2

tech-stack:
  added: []
  patterns:
    - "One ejabberd.yml serves both servers; EJABBERD_MACRO_PEER and EJABBERD_MACRO_REGISTER_API differ per server"
    - "Access rules that must OR use one list item per ACL"
    - "Client containers trust B by mounting B's volume read-only, never by disabling verification"

key-files:
  created: []
  modified:
    - xmpp/ejabberd/ejabberd.yml
    - docker-compose.yml
    - xmpp/client/chat_xmpp/client.py
    - xmpp/client/chat_xmpp/smoke.py

key-decisions:
  - "B's register permission comes from an access-rule macro (REGISTER_API: nobody on A, all on B), so one shared config keeps A's 403"
  - "B's certificate is trusted by mounting ejabberd-b-data read-only into the smoke container"

requirements-completed: [XMPP-05]

duration: 11min
completed: 2026-11-29
status: complete
plan_head_before: ae335e90c6b079fe78144a5dd52c41bc2ef4e59d
plan_head_after: 1f9c7ccf20c3777045b5ec2c0a743a37b19aac8c
commits: 2

coverage:
  - id: D1
    description: "A user on a.chat.test and a user on b.chat.test exchange one-to-one messages in both directions over s2s dialback"
    requirement: XMPP-05
    verification:
      - kind: e2e
        ref: "docker compose run --rm xmpp-smoke#federation: a to b delivered, b to a delivered"
        status: pass
    human_judgment: false
  - id: D2
    description: "Only the peer federates: each server refuses a message to a non-peer domain with forbidden"
    verification:
      - kind: e2e
        ref: "docker compose run --rm xmpp-smoke#federation: a to a non-peer domain refused, b to a non-peer domain refused"
        status: pass
    human_judgment: false
  - id: D3
    description: "A local user's XEP-0191 block of b.chat.test stops delivery and the sender gets an error"
    verification:
      - kind: e2e
        ref: "docker compose run --rm xmpp-smoke#federation: blocked domain delivers nothing, blocked sender gets an error"
        status: pass
    human_judgment: false
  - id: D4
    description: "ejabberd-b is a bare server with its own volume, host port 5223, no published 5269 or 5281, and no depends_on"
    verification:
      - kind: other
        ref: "docker compose config assertion and docker compose port checks from the plan verify"
        status: pass
    human_judgment: false
  - id: D5
    description: "B accounts exist only through ejabberdctl register or B's register API; server A answers 403 to register; no in-band registration module"
    verification:
      - kind: other
        ref: "ejabberdctl register on ejabberd-b, urllib probe from backend to ejabberd:5281/api/register = 403, grep -c mod_register = 0"
        status: pass
    human_judgment: false
---

# Phase 10 Plan 01: Federation tracer Summary

**Two ejabberd servers (a.chat.test, b.chat.test) federate peer-only over s2s dialback in plain docker compose up, proven by the xmpp-smoke in both directions, against non-peer domains and against a domain block**

## Performance

- **Duration:** 11 min
- **Started:** 2026-11-29T20:05:57Z
- **Completed:** 2026-11-29T20:16:53Z
- **Tasks:** 3 (1 checkpoint resolved by the orchestrator, 2 executed)
- **Files modified:** 4

## Task 1 decision record

The user answered the confirmation checkpoint through the orchestrator at 2026-11-29T20:04:38.963Z with: "Confirm all".

The user confirmed D-05, D-16, the one-way D-21 column users.is_admin, the advisor readings D-01, D-13 and D-24, and the K029 exception for the archive aggregate.

The K029 exception covers the Seq Scan and the row estimates

## Accomplishments

- Server B (`ejabberd-b`) starts with plain `docker compose up`, internal auth, friends-only off, its own volume, c2s on host port `XMPP_B_C2S_PORT` (5223); 5269 and 5281 are published on no host port.
- Both servers accept inbound s2s on 5269 through `ejabberd_s2s_in`; `s2s_access` allows only the `peer` ACL (`PEER` = the other server's vhost); dialback and bidi modules carry the self-signed link.
- The peer is the only domain exempt from friends-only (`stranger_exempt` list, one item per ACL); local strangers on A are still refused.
- `register` over `mod_http_api` is allowed by access rule `REGISTER_API`: `nobody` on A (403 verified), `all` on B.
- Smoke `federation()`: peer account on B, a to b and b to a delivery, forbidden for a non-peer domain from both servers, domain block with sender error, unblock.

## Task Commits

1. **Task 1: Confirm the decisions** - resolved by the orchestrator, no commit
2. **Task 2: Tracer, messages both ways** - `b425ad6` (feat)
3. **Task 3: Peer-only federation, block list, B account rules** - `1f9c7cc` (test)

**Plan metadata:** committed with this SUMMARY (docs)

## Files Created/Modified

- `xmpp/ejabberd/ejabberd.yml` - s2s listener, peer ACL and access rules, register permission group, dialback and bidi
- `docker-compose.yml` - ejabberd-b service and volume, A's PEER macro, smoke mounts of B's certificate and the B dependency
- `xmpp/client/chat_xmpp/client.py` - peer constants, `connect_session` host and cafile keywords, `register_peer_account`, xep_0191 plugin
- `xmpp/client/chat_xmpp/smoke.py` - `federation()` and `error_from`

## Evidence

- Tracer: smoke printed `ok   federation: a to b delivered` and `ok   federation: b to a delivered`, ended `XMPP SMOKE OK`. The first message did not bounce after the fresh start because `up --wait` had both healthchecks green before the smoke ran (Pitfall 4 not hit).
- Manual D-02 command on B: `docker compose exec ejabberd-b ejabberdctl register x1795983106r b.chat.test xmpp-pass-r1` answered `User x1795983106r@b.chat.test successfully registered` (exit 0); the account was unregistered afterwards. `grep -c mod_register xmpp/ejabberd/ejabberd.yml` is 0, so no in-band registration is offered.
- Server A `register` through the API from the backend container answered 403.
- K020 proof: with `stranger_exempt` switched to `deny: all` and the images rebuilt, the smoke failed at `FAIL federation: a to b delivered: None` (B runs the same file, so its inbound side refused too), and a one-off b to a send showed the sender receiving `<policy-violation/>` with text "Messages from strangers are rejected" while a received nothing. The file was restored with `git checkout -- xmpp/ejabberd/ejabberd.yml` and the final smoke passed with all federation checks.
- Final state: `docker compose up -d --build --wait` healthy, smoke exit 0, `ruff check ../xmpp/client` passes.

## Decisions Made

- B's register permission comes from an access-rule macro (`REGISTER_API`), one shared config.
- B's certificate is trusted by mounting B's volume read-only into the smoke container; verification stays on.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Pre-existing ruff B023 in rooms() failed the plan's verify gate**
- **Found during:** Task 2
- **Issue:** `uv --directory backend run ruff check ../xmpp/client` (part of the plan verify) already failed at HEAD with B023 on the lambda in `rooms()` that reads the loop variables `other_nick` and `other_bare`
- **Fix:** bound both through lambda default arguments; behavior unchanged because the lambda runs inside the same loop iteration
- **Files modified:** xmpp/client/chat_xmpp/smoke.py
- **Verification:** ruff check passes; the full smoke including the muc steps passes
- **Committed in:** b425ad6

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** none on behavior; the plan's lint gate could not pass otherwise.

## Issues Encountered

None. `ruff format --check` reports smoke.py as unformatted because the file keeps an 88-column style that the backend's 100-column config rewraps; this predates the plan and is not part of its gate.

## Known Stubs

None.

## Threat Flags

None. The new surfaces (5269 s2s, B's register API on 5281, B's c2s 5223) are the ones in the plan's threat model.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Plan 10-02 onward can use `ejabberd-b`, `XMPP_B_C2S_PORT`, `register_peer_account` and the `peer` ACL. Plan 10-09 appends a second item to `stranger_exempt` for the gateway (OR, not AND). Plan 10-05 Task 2 reads the line "The K029 exception covers the Seq Scan and the row estimates" above.

## Self-Check: PASSED

- Files exist: ejabberd.yml, docker-compose.yml, client.py, smoke.py
- Commits `b425ad6` and `1f9c7cc` are ancestors of HEAD

---
*Phase: 10-federation-load-test-admin-screens-and-bridge*
*Completed: 2026-11-29*
