---
phase: 09-jabber-client-access
plan: 05
subsystem: backend
tags: [xmpp, ejabberd, httpx, roster, friends, smoke]
requires:
  - phase: 09-jabber-client-access
    provides: "ejabberd admin API on 5281, friends-only filter and the xmpp-smoke client (plans 01 to 04)"
provides:
  - "XmppClient and singleton xmpp_client: one call point plus helpers for roster, kick, unregister and MUC room commands, errors mapped to XmppUnavailable"
  - "Settings XMPP_API_URL, XMPP_API_TIMEOUT_SECONDS, XMPP_DOMAIN, XMPP_MUC_DOMAIN, XMPP_API_ENABLED"
  - "autouse xmpp_calls fixture keeping every backend test off ejabberd"
  - "accept_write_step after-commit work writes both roster items (group Friends, subscription both)"
  - "smoke friend checks: presence, chat, chat state, rosters, unsubscribe and offline delivery"
affects: [09-06, 09-07, 09-08, 09-09, 09-10]
actuals:
  tokens: 6111
  tasks: 3
  commits: 2
plan_head_before: e2c0dd5ae9a347314fe99be47a0a14f237f20eda
plan_head_after: 961cfbc566cce50f6eba4252595e2904dd74fd92
tech-stack:
  added: ["httpx 0.29.0 promoted from dev to runtime dependency (same version and hashes)"]
  patterns:
    - "outbound admin client in the mail_client shape with one patchable call method"
    - "one run_after_commit per ejabberd call so a failing call never skips the next"
key-files:
  created:
    - backend/app/services/xmpp_client.py
    - backend/tests/test_services/test_xmpp_client.py
  modified:
    - backend/pyproject.toml
    - backend/uv.lock
    - backend/app/core/config.py
    - backend/tests/conftest.py
    - backend/app/services/friend_request.py
    - backend/tests/test_services/test_friend_request.py
    - xmpp/client/chat_xmpp/smoke.py
key-decisions:
  - "The full ejabberd command set lands in one client so plans 06 to 09 only call it"
  - "XMPP_API_ENABLED stays out of docker-compose.yml; only the Phase 8 capacity run container turns the pushes off with -e"
  - "The smoke reads rosters from slixmpp client_roster, because get_roster() answers an empty versioned result after the login fetch"
requirements-completed: [XMPP-02, XMPP-04]
duration: 8min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "XmppClient posts the RESEARCH Pattern 2 body for every command, maps non-200 and httpx errors to XmppUnavailable, treats Room already exists as success and sends nothing when disabled"
    requirement: XMPP-02
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_client.py"
        status: pass
    human_judgment: false
  - id: D2
    description: "Accepting a friend request writes both roster items after the commit; a failing first call lets the second run and the accept answers 204"
    requirement: XMPP-02
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_friend_request.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "Two web friends on a.chat.test see each other's presence and exchange chat messages and chat states, keep subscription both after unsubscribe stanzas, and receive a message sent while offline"
    requirement: XMPP-02
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: friends checks"
        status: pass
    human_judgment: false
---

# Phase 9 Plan 05: Friend accept writes the Jabber roster pair Summary

**ejabberd admin API client with the whole phase command set, and a friend accept that writes both roster items after the commit so friends see presence and chat over Jabber, online and offline.**

## Performance

- **Duration:** 8 min
- **Tasks:** 3 (Task 1 was the human package checkpoint)
- **Files modified:** 9

## Accomplishments
- `XmppClient` (`backend/app/services/xmpp_client.py`) in the `MailClient` shape: `call`, then add/delete roster item, list roster items, kick, unregister, create/destroy room, set room option, set affiliation, room affiliations, room options, online rooms. The MUC address `room-<chat_id>` is built only there.
- Five Settings fields; the default stack always pushes. `XMPP_API_ENABLED=false` is for the Phase 8 capacity run container only.
- `accept_write_step` runs one `run_after_commit` per roster direction after the web events.
- Backend suite: 940 passed; ruff, ruff format and mypy clean.
- `docker compose run --rm xmpp-smoke` exits 0 with the new friend checks.

## Task Commits

1. **Task 1: Confirm httpx 0.29.0** - no commit (human checkpoint, approved)
2. **Task 2: ejabberd admin API client** - `af8840a` (feat)
3. **Task 3: accept writes the roster pair** - `961cfbc` (feat)

## Package legitimacy approval (Task 1, T-09-SC)

The user answered "approved" in the orchestrator session on 2026-11-29T11:51:05.750Z. Facts shown: httpx 0.29.0 uploaded 2026-11-26 to PyPI, license BSD-3-Clause, author Tom Christie (encode), source https://github.com/encode/httpx, not yanked, files `httpx-0.29.0-py3-none-any.whl` and `httpx-0.29.0.tar.gz`, both sha256 hashes present in `backend/uv.lock`. After the move `uv lock` kept version 0.29.0 and the same hashes (diff touches only the dependency lists).

## D-11 spike check (Task 3 step 4)

Two fresh users `p1795954267a` and `p1795954267b` were registered through REST, made web friends (a sent, b accepted), and neither had logged in over XMPP:

- `ejabberdctl get_roster p1795954267a a.chat.test`: `p1795954267b@a.chat.test  p1795954267b  both  undefined  Friends`
- `ejabberdctl get_roster p1795954267b a.chat.test`: `p1795954267a@a.chat.test  p1795954267a  both  undefined  Friends`
- First XMPP login of `p1795954267b` with `connect_session`: roster lists `p1795954267a@a.chat.test` with subscription `both` (slixmpp adds the user's own JID with `none`).

A roster write needs no prior login; D-11 holds.

## Decisions Made
- Each ejabberd call is its own `run_after_commit`; a failing hub publish earlier in the same closure skips the roster writes, which plan 09's reconcile repairs.
- The API 204 test lives in `test_services/test_friend_request.py` with helpers imported from `test_api/test_friend_requests.py`.

## Deviations from Plan

**1. [Rule 1 - Bug] Smoke roster check read an empty result**
- **Found during:** Task 3
- **Issue:** `get_roster()` answers an empty versioned result after the login fetch, so `roster["roster"]["items"]` is `{}`.
- **Fix:** `roster_subscriptions` reads `client.client_roster` after `get_roster()`.
- **Files modified:** xmpp/client/chat_xmpp/smoke.py
- **Commit:** 961cfbc

**Total deviations:** 1 auto-fixed (1 bug). **Impact:** none on the plan scope.

## Issues Encountered
- Plan 04's check "stranger j: roster unchanged" reads the same empty `get_roster()` result, so its "not in listed" half passes whatever the roster holds. Not changed here (out of scope); worth fixing with `client_roster` when plan 04's smoke is next touched.
- The edge-probe truth on message ordering between friends is a backstop, not tested (stock ejabberd c2s ordering).

## Known Stubs

None.

## Threat Flags

None. The only new surface is the outbound admin API call already named in T-09-23 to T-09-25.

## Next Phase Readiness
Plans 06 to 09 call `xmpp_client` directly; the autouse `xmpp_calls` fixture is the mock point. Plan 10 must add `-e XMPP_API_ENABLED=false` to the Phase 8 capacity run command.

## Self-Check: PASSED
- `backend/app/services/xmpp_client.py`, `backend/tests/test_services/test_xmpp_client.py`: present
- Commits `af8840a`, `961cfbc`: in HEAD ancestry
- Acceptance greps: class XmppClient 1, XMPP_API_URL 1, Room already exists 1, def xmpp_calls 1, httpx in dependencies 1, XMPP_API_ENABLED in config 1 and in docker-compose.yml 0, add_roster_item calls 2
