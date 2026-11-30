---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 10
subsystem: xmpp-bridge
tags: [slixmpp, ejabberd, gateway, bridge, policy]

requires:
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: gateway component, deliver_jabber_message, BridgedMessageCreate (plan 10-09)
provides:
  - "XmppBridge.send_dialog_message: sends from <author>@gw.a.chat.test to <partner>@a.chat.test, warns and returns when the component is not connected"
  - "MessageService.send queues the bridge call after commit for dialog messages that are not replies, text plus an [attachment: name] line"
  - "deliver_jabber_message maps every D-28 refusal to its XMPP error and stores nothing"
  - "smoke bridge(web): web to Jabber, one policy refusal, nothing stored"
affects: [10-11]

actuals:
  tokens: 5225
  tasks: 2
  commits: 2
plan_head_before: cc7093ad0bee2d8d9813b37eebddccfc66a6afa9
plan_head_after: c2dd49528c8c95d5c727b9c010b19c4c320dc779

tech-stack:
  added: []
  patterns:
    - "message.py imports xmpp_bridge at module top; the gateway module imports no service module, so no cycle"
    - "bridge call is a closure under run_after_commit, so a failure after commit only logs"

key-files:
  created:
    - backend/tests/test_services/test_xmpp_gateway.py
    - backend/tests/test_services/test_xmpp_inbound.py
  modified:
    - backend/app/services/xmpp_gateway.py
    - backend/app/services/xmpp_inbound.py
    - backend/app/services/message.py
    - xmpp/client/chat_xmpp/smoke.py

key-decisions:
  - "Error condition policy-violation is added to slixmpp Error.conditions at import of xmpp_inbound, because slixmpp 1.17.0 silently drops conditions outside its set (the reply came back as feature-not-implemented)"
  - "Oversize, NUL and blank text are caught by constructing BridgedMessageCreate (validation error becomes not-acceptable), so there is no second byte-count check"
  - "post_refusal is asked in the handler before send as the plan states; send asks it again and its 403 stays mapped for races"

requirements-completed: [XMPP-11]

coverage:
  - id: D1
    description: "A web message in a personal dialog reaches the partner's Jabber client from the author's gateway address"
    requirement: XMPP-11
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_gateway.py#test_the_gateway_sends_from_the_author_s_gateway_address_to_the_partner_login"
        status: pass
      - kind: e2e
        ref: "docker compose run --rm xmpp-smoke: 'bridge: web message reaches b's Jabber client' then XMPP SMOKE OK"
        status: pass
    human_judgment: false
  - id: D2
    description: "Replies, edits, deletes and room messages are not bridged; refused and duplicate sends make no bridge call"
    requirement: XMPP-11
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_gateway.py (reply, edit and delete, room, policy refusal, duplicate tests)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Refused Jabber messages get policy-violation, not-acceptable or service-unavailable and nothing is stored; 3072 bytes accepted, 3073 refused; body-less stanzas ignored"
    requirement: XMPP-11
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_inbound.py"
        status: pass
      - kind: e2e
        ref: "docker compose run --rm xmpp-smoke: 'bridge: a refused Jabber message gets policy-violation', 'the refused message is not stored'"
        status: pass
    human_judgment: false
  - id: D4
    description: "The gateway survives an ejabberd restart without a backend restart"
    verification:
      - kind: e2e
        ref: "docker compose restart ejabberd; docker compose run --rm xmpp-smoke ends XMPP SMOKE OK; ejabberd log shows a second component handshake"
        status: pass
    human_judgment: false

duration: 12 min
completed: 2026-11-29
status: complete
---

# Phase 10 Plan 10: Bridge web to Jabber and refusal mapping Summary

**Web dialog messages now reach the partner's Jabber client from the author's gw.a.chat.test address after commit, and every refused Jabber message answers with its XMPP error and stores nothing; the smoke proves both directions and one refusal, also after an ejabberd restart**

## Performance

- **Duration:** 12 min
- **Started:** 2026-11-29T21:04:27Z
- **Completed:** 2026-11-29T21:16:00Z
- **Tasks:** 2
- **Files modified:** 6 (2 created)
- **Bridge box:** created 2026-11-29T20:53:03Z, ends 2026-11-30T00:53:03Z; about 23 min elapsed at the end of this plan

## Accomplishments

- `send_dialog_message` uses `mto=<partner>@a.chat.test`, `mfrom=<author>@gw.a.chat.test`, never the author or the gateway domain
- `MessageService.send` bridges dialog messages that are not replies inside a `run_after_commit` closure; refused (403) and duplicate (409) sends raise before it
- Inbound handler order: ignore no-body or other types, foreign sender, validation (bytes, NUL, blank), unknown user, no dialog or `post_refusal`, then `send` with 403 and 422 mapped and anything else logged as internal-server-error
- Smoke: web message arrives at b's Jabber client from `<a>@gw.a.chat.test`; after a ends the friendship, b's message gets policy-violation with the stranger text and is not in the dialog history
- Reconnect proof: after `docker compose restart ejabberd` and `up -d --wait`, the smoke passes again with the backend untouched

## K020 mutation proofs

| Mutation | Failing test |
|----------|--------------|
| dropped `and obj_in.reply_to_seq is None` | test_a_reply_is_not_bridged |
| `mto` built from the author and the gateway domain | test_the_gateway_sends_from_the_author_s_gateway_address_to_the_partner_login |
| bridge call placed before the policy check | test_a_send_refused_by_policy_is_not_bridged, test_a_duplicate_client_msg_id_is_not_bridged_twice, test_a_room_message_is_not_bridged, test_a_reply_is_not_bridged and 4 more (8 failed in all) |

All three mutations were reverted; the committed code passes.

## Task Commits

1. **Task 1: web message reaches the partner's Jabber client** - `3518d9f` (feat)
2. **Task 2: refused Jabber messages get the right XMPP error** - `c2dd495` (feat)

**Plan metadata:** the docs commit that follows this SUMMARY

## Decisions Made

See key-decisions. Pitfall 11 holds: the foreign-sender branch is unit-tested only.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] slixmpp 1.17.0 dropped the policy-violation condition**
- **Found during:** Task 2, first run of the inbound tests
- **Issue:** setting `reply["error"]["condition"] = "policy-violation"` is ignored because the condition is not in `Error.conditions`; the reply carried feature-not-implemented
- **Fix:** `Error.conditions.add("policy-violation")` at module level in xmpp_inbound with a one-line why comment (RESEARCH A9 flagged this to confirm)
- **Files modified:** backend/app/services/xmpp_inbound.py
- **Verification:** inbound tests assert the condition; smoke `bounced` sees policy-violation
- **Committed in:** c2dd495

**2. [Process] Tests written after the implementation in Task 1**
- Implementation was a small, fully specified change, so tests followed it; the three K020 mutation runs above show each test fails when its behavior breaks. No separate RED commit.

**3. [Process] Plan-text Co-Authored-By trailer omitted**
- The orchestrator reminder asks for an attribution trailer; the user's global rule K026 forbids one and a hook blocks it, so commits carry none.

---

**Total deviations:** 1 auto-fixed (1 bug), 2 process notes
**Impact on plan:** none on scope.

## Issues Encountered

- A test stanza stream needs `use_message_ids = False` for `reply()`; set on the recording stream in the tests.

## Verification

- `pytest` full backend suite: 1064 passed
- `ruff check . ../xmpp/client`, `ruff format --check`, `mypy app`: clean
- Import check of message, xmpp_inbound, xmpp_gateway: exit 0
- Acceptance greps: send_dialog_message 1, xmpp_bridge in message.py 2, module-top import 1, [attachment: 1, not-acceptable 2, service-unavailable 2, post_refusal 1
- `docker compose up -d --build --wait` then `docker compose run --rm --build xmpp-smoke`: ok for both bridge directions and the refusal, ends XMPP SMOKE OK; second run after the ejabberd restart also ends XMPP SMOKE OK

## Known Stubs

None.

## Threat Flags

None beyond the plan's register (T-10-22, T-10-23, T-10-SC): inbound delivery goes through `post_refusal`, oversize text is refused before storage, the gateway addresses only the partner login from the author's gateway address.

## Next Phase Readiness

Ready for 10-11: README and the hand check with a real Jabber client. The smoke ends with a and b not friends, no ban either way. The bridge box has about 3 h 37 min left.

## Self-Check: PASSED

- Files created exist: test_xmpp_gateway.py, test_xmpp_inbound.py
- Commits 3518d9f and c2dd495 are ancestors of HEAD; rev-list count from plan_head_before is 2

---
*Phase: 10-federation-load-test-admin-screens-and-bridge*
*Completed: 2026-11-29*
