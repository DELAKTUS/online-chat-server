---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 09
subsystem: xmpp-bridge
tags: [slixmpp, ejabberd, xep-0114, component, gateway, bridge]

requires:
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: green gate run of success criteria 1 to 4 (plan 10-08)
provides:
  - "Branch gsd/phase-10-bridge forked from gsd/phase-01-runnable-stack-and-accounts at 090b93567dd56a221677a172cd78d0096b6f03ef"
  - "GatewayComponent and XmppBridge (start(on_message), stop) with singleton xmpp_bridge, reconnecting after an ejabberd restart"
  - "deliver_jabber_message: Jabber message to alice@gw.a.chat.test stored as the sender's message in the dialog through message_service.send with client_msg_id NULL"
  - "ejabberd_service listener on 5347 (GW_IP, GW_SECRET) with gateway ACL admitted by a second stranger_exempt item"
  - "BridgedMessageCreate (optional client_msg_id); smoke step bridge(web)"
affects: [10-10, 10-11]

actuals:
  tokens: 6121
  tasks: 2
  commits: 1
plan_head_before: 090b93567dd56a221677a172cd78d0096b6f03ef
plan_head_after: 92f195873a997ca021125a1b4f979baad2e02ae2

tech-stack:
  added: [slixmpp 1.17.0 (backend), aiodns 4.0.4, pyasn1 0.6.5, pyasn1-modules 0.4.2, pycares 5.2.1]
  patterns:
    - "gateway module imports no service module; lifespan is the only place that joins xmpp_gateway and xmpp_inbound"
    - "component constructed inside the running loop by lifespan, reconnect through disconnected and connection_failed handlers with a delay setting"

key-files:
  created:
    - backend/app/services/xmpp_gateway.py
    - backend/app/services/xmpp_inbound.py
  modified:
    - backend/pyproject.toml
    - backend/uv.lock
    - backend/app/core/config.py
    - backend/app/schemas/message.py
    - backend/app/services/message.py
    - backend/app/core/lifespan.py
    - backend/tests/test_core/test_lifespan.py
    - xmpp/ejabberd/ejabberd.yml
    - docker-compose.yml
    - xmpp/client/chat_xmpp/smoke.py

key-decisions:
  - "BridgedMessageCreate is the base schema (optional client_msg_id) and MessageCreate subclasses it with the id required, because mypy rejects a subclass that widens a field type; message_service.send takes BridgedMessageCreate"
  - "XmppBridge.stop is a coroutine, awaited by the lifespan; GatewayComponent.connect_to_server is the single guarded connect used for start and for every retry"
  - "Inbound refusal in this plan is one mapping: no sender, no recipient, no dialog or an HTTPException from send answers policy-violation with the stranger text; plan 10-10 refines it"

requirements-completed: [XMPP-11]

coverage:
  - id: D1
    description: "A Jabber message from a.chat.test to alice@gw.a.chat.test appears in alice's web dialog as the sender's message"
    requirement: XMPP-11
    verification:
      - kind: e2e
        ref: "docker compose run --rm xmpp-smoke: 'bridge: Jabber message appears in the web dialog' then XMPP SMOKE OK"
        status: pass
    human_judgment: false
  - id: D2
    description: "The gateway component starts with the backend, stops on shutdown and reconnects after an ejabberd restart"
    verification:
      - kind: unit
        ref: "backend/tests/test_core/test_lifespan.py#test_lifespan_starts_the_bridge_once_and_stops_it_on_shutdown"
        status: pass
      - kind: other
        ref: "docker compose restart ejabberd; ejabberd log shows a second 'Accepted external component handshake authentication for gw.a.chat.test'"
        status: pass
    human_judgment: false
  - id: D3
    description: "The 5347 component listener is reachable only on the compose network on A and bound to loopback on B"
    verification: []
    human_judgment: true
    rationale: "Port exposure is read from compose and the ejabberd config, no automated check asserts it"

duration: 11 min
completed: 2026-11-29
status: complete
---

# Phase 10 Plan 09: Bridge gateway component, Jabber to web Summary

**slixmpp gateway component for gw.a.chat.test in the backend turns a Jabber message to alice@gw.a.chat.test into the sender's message in the web dialog, with an ejabberd_service listener on 5347, reconnect after an ejabberd restart and a smoke step**

## Performance

- **Duration:** 11 min
- **Started:** 2026-11-29T20:52:38Z
- **Completed:** 2026-11-29T21:03:20Z
- **Tasks:** 2 (Task 1 resolved by the orchestrator, Task 2 committed)
- **Files modified:** 12

## Bridge time box

- **Base branch:** gsd/phase-01-runnable-stack-and-accounts, HEAD 090b93567dd56a221677a172cd78d0096b6f03ef (holds plans 10-01 to 10-08)
- **Branch created:** gsd/phase-10-bridge at 2026-11-29T20:53:03Z (reflog unix 1795985583)
- **4-hour box ends:** 2026-11-30T00:53:03Z
- **Elapsed at the end of this plan:** about 10 min

## Task 1: package legitimacy gate

The checkpoint was answered by the user in this session at 2026-11-29T20:04:38.963Z through the orchestrator: "Approved". Facts presented before the question: PyPI JSON for slixmpp 1.17.0 gives license expression MIT, upload time 2026-07-08, cp313 manylinux wheels for x86_64 (sha256 dc36d96ccc93604f3ab0b59e49d954fc720c275fb1af63d5c521884b54cf96b7) and aarch64 (sha256 8f5709541857ee9152da577df4af1fcf9241b2809f2720afaf2b1d27324e36da); both hashes equal the slixmpp entries in xmpp/client/uv.lock. After `uv add`, backend/uv.lock carries the same two sha256 values (one match each). No other new direct package; the transitive aiodns 4.0.4, pyasn1 0.6.5, pyasn1-modules 0.4.2 and pycares 5.2.1 are the same versions xmpp/client/uv.lock already locks.

## Spike output (go/no-go, run before any backend code)

Throwaway script in the session scratchpad, run in the xmpp-smoke image on the compose network against the rebuilt ejabberd A (not committed):

```
register 201
component session up
client session up
client got alice@gw.a.chat.test sp1795985687@a.chat.test chat spike-comp-to-client
client received: spike-comp-to-client 0.09s
component got sp1795985687@a.chat.test/5692353454895408752884 alice@gw.a.chat.test chat spike-client-to-comp
component received: spike-client-to-comp 0.04s
SPIKE OK
```

One message each way within 0.1 s. The spike passed, so the box continued.

## Accomplishments

- Component on gw.a.chat.test connects to ejabberd A on 5347 (default secret), admitted as a sender by the second stranger_exempt item
- Jabber to web: bob@a.chat.test to alice@gw.a.chat.test is stored as bob's message in the bob and alice dialog with client_msg_id NULL; smoke polls alice's REST history and sees it
- Lifespan starts the bridge after the workers and stops it on shutdown; after `docker compose restart ejabberd` the component handshakes again (2 s retry); `docker compose restart backend` shuts down cleanly
- Import graph: xmpp_gateway imports no service module, xmpp_inbound imports message_service, message.py imports neither, lifespan joins both

## Task Commits

1. **Task 1: Confirm slixmpp 1.17.0** - no commit (checkpoint, no files)
2. **Task 2: Tracer: spike, then Jabber message lands in the web dialog** - `92f1958` (feat)

**Plan metadata:** the docs commit that follows this SUMMARY

## Files Created/Modified

- `backend/app/services/xmpp_gateway.py` - GatewayComponent, XmppBridge, xmpp_bridge singleton
- `backend/app/services/xmpp_inbound.py` - deliver_jabber_message and the error reply helper
- `backend/app/schemas/message.py` - BridgedMessageCreate base, MessageCreate narrows client_msg_id to required
- `backend/app/services/message.py` - send accepts BridgedMessageCreate
- `backend/app/core/config.py` - XMPP_GATEWAY_DOMAIN, SECRET, HOST, PORT, RETRY_SECONDS
- `backend/app/core/lifespan.py` - starts and stops the bridge
- `backend/tests/test_core/test_lifespan.py` - autouse stub for start and stop, one test of the lifecycle
- `xmpp/ejabberd/ejabberd.yml` - GW, GW_SECRET, GW_IP macros, gateway ACL, ejabberd_service listener, second stranger_exempt item
- `docker-compose.yml` - GW macros on ejabberd A, XMPP_GATEWAY_SECRET on backend; B keeps the loopback default, no port published
- `xmpp/client/chat_xmpp/smoke.py` - bridge(web) and dialog_has
- `backend/pyproject.toml`, `backend/uv.lock` - slixmpp==1.17.0

## Decisions Made

See key-decisions. No inbound handler tests here: plan 10-10 writes them first, as its own plan text says.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] EJABBERD_MACRO_GW_IP "::" parsed as a YAML map**
- **Found during:** Task 2, rebuild of ejabberd A for the spike
- **Issue:** the env value `::` is parsed as YAML by ejabberd, so `listen->3->ip` became a map and ejabberd restarted in a loop
- **Fix:** compose value is `'"::"'`, which reaches ejabberd as the string `"::"`
- **Files modified:** docker-compose.yml
- **Verification:** ejabberd healthy, component handshake accepted from the backend
- **Committed in:** 92f1958

**2. [Rule 3 - Blocking] BridgedMessageCreate cannot subclass MessageCreate under mypy**
- **Found during:** Task 2, `mypy app`
- **Issue:** a subclass widening `client_msg_id` to `UUID | None` is an incompatible override; the pydantic plugin also rejected `Field(None, ...)` positional defaults when constructing the model
- **Fix:** BridgedMessageCreate holds the fields with the id optional, MessageCreate subclasses it and requires the id; defaults written `Field(default=None, ...)`; `message_service.send` annotated with BridgedMessageCreate. Wire shape of MessageCreate is unchanged (test_openapi and test_schemas pass)
- **Files modified:** backend/app/schemas/message.py, backend/app/services/message.py
- **Verification:** mypy clean, 1035 backend tests pass
- **Committed in:** 92f1958

---

**Total deviations:** 2 auto-fixed (1 bug, 1 blocking)
**Impact on plan:** plan 10-10 and 10-11 must import BridgedMessageCreate as the base, not as a subclass of MessageCreate. No scope change.

## Issues Encountered

- `ruff format ../xmpp/client` from the backend config reformatted unrelated lines in xmpp/client; reverted, the new smoke code is written in that file's own style.

## Verification

- `pytest` lifespan and messages API: 86 passed; full backend suite: 1035 passed
- `ruff check . ../xmpp/client`, `mypy app`, `uv lock --check`: clean
- `docker compose up -d --build --wait` then `docker compose run --rm --build xmpp-smoke`: ends `ok   bridge: Jabber message appears in the web dialog` and `XMPP SMOKE OK`
- Acceptance greps: slixmpp pin 1, ComponentXMPP 1, deliver_jabber_message 1, service imports in gateway 0, on_message=deliver_jabber_message 1, ejabberd_service 1, allow: gateway 1, BridgedMessageCreate 1

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Threat Flags

None beyond the plan's register (T-10-20, T-10-21, T-10-SC): the 5347 listener is unpublished on A and bound to loopback on B.

## Next Phase Readiness

Ready for 10-10: web to Jabber direction and the refusal mapping on the same branch. The bridge box has about 3 h 50 min left. The smoke leaves a and b friends with no ban and closes b's Jabber session at the end of bridge(web); plan 10-10 inserts its steps before that close.

## Self-Check: PASSED

- Files created exist: xmpp_gateway.py, xmpp_inbound.py
- Commit 92f1958 is an ancestor of HEAD; git rev-list count from plan_head_before is 1

---
*Phase: 10-federation-load-test-admin-screens-and-bridge*
*Completed: 2026-11-29*
