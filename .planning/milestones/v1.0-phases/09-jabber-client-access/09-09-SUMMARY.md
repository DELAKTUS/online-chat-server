---
phase: 09-jabber-client-access
plan: 09
subsystem: backend
tags: [xmpp, ejabberd, reconcile, roster, muc, lifespan]
requires:
  - phase: 09-jabber-client-access
    provides: "xmpp_client roster, room and affiliation calls, banned_usernames_by_room and the xmpp_calls fixture (plans 05, 07)"
provides:
  - "policy.messaging_username_pairs: every friendship without a ban either way as usernames, from one query"
  - "XmppSyncService.reconcile_rosters, reconcile_rooms, reconcile and run, singleton xmpp_sync"
  - "Lifespan task xmpp-reconcile: first pass at once, retry after XMPP_RECONCILE_RETRY_SECONDS, then every XMPP_RECONCILE_SECONDS"
affects: [09-10]
actuals:
  tokens: 5612
  tasks: 3
  commits: 3
plan_head_before: 89da1adb4c088231efe4d6c0a121348f6bd5d55f
plan_head_after: 38e006d45c3d6197ae9e38451ee6d3b1f647d0b5
tech-stack:
  added: []
  patterns:
    - "reconcile derives the desired state from the web database and diffs it against ejabberd, managing only a.chat.test pairs and room-<digits> MUCs"
key-files:
  created:
    - backend/app/services/xmpp_sync.py
    - backend/tests/test_services/test_xmpp_sync.py
  modified:
    - backend/app/repositories/friendship.py
    - backend/app/policy.py
    - backend/app/core/config.py
    - backend/app/core/lifespan.py
    - backend/tests/test_core/test_lifespan.py
key-decisions:
  - "Local-domain filtering uses xmpp_client.domain and xmpp_client.muc_domain, the values the client already sends"
  - "One merged log_worker_exit callback serves both lifespan workers and logs the task name"
requirements-completed: [XMPP-03, XMPP-04]
duration: 7min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "Allowed roster pairs come from the policy: friendships with no ban either way"
    requirement: XMPP-04
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_sync.py#test_the_allowed_pairs_are_the_friendships_without_a_ban_either_way"
        status: pass
    human_judgment: false
  - id: D2
    description: "A roster pass adds missing items and deletes stale ones on a.chat.test and never touches gw.a.chat.test or b.chat.test contacts"
    requirement: XMPP-04
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_sync.py#test_rosters_gain_the_missing_items_and_lose_the_stale_ones_on_the_local_domain_only"
        status: pass
      - kind: integration
        ref: "live: accept writes the roster item, a deleted item is back 2 s after a backend restart"
        status: pass
    human_judgment: false
  - id: D3
    description: "A room pass creates, destroys, retitles MUCs and makes outcasts exactly the banned users"
    requirement: XMPP-03
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_xmpp_sync.py#test_outcasts_become_exactly_the_banned_users_of_the_local_domain"
        status: pass
      - kind: integration
        ref: "live: a stale outcast on a probe room was set back to none by the startup pass"
        status: pass
    human_judgment: false
  - id: D4
    description: "The reconcile runs as xmpp-reconcile without blocking startup, retries on failure and stops on shutdown"
    requirement: XMPP-03
    verification:
      - kind: unit
        ref: "backend/tests/test_core/test_lifespan.py#test_a_blocked_reconcile_does_not_delay_the_lifespan"
        status: pass
    human_judgment: false
---

# Phase 9 Plan 09: Jabber Reconcile Summary

**One lifespan task repairs ejabberd from the web database at start and every 5 minutes: roster items for allowed friend pairs, public-room MUCs with titles, descriptions and outcasts, touching only a.chat.test pairs and room-<digits> rooms.**

## Performance

- **Duration:** 7 min
- **Tasks:** 3
- **Files modified:** 7

## Accomplishments
- `policy.messaging_username_pairs` returns friendships with no ban either way as usernames in one query built on `messaging_allowed_clause`.
- `reconcile_rosters` adds every allowed pair missing from the subscription-both items and deletes every other item between two local users; items naming gw.a.chat.test or b.chat.test are never read as managed.
- `reconcile_rooms` creates missing public-room MUCs, destroys room-<digits> MUCs with no public room, fixes title and description, and makes local outcasts equal the room's bans.
- `xmpp_sync.run` runs under the lifespan as `xmpp-reconcile`; `XmppUnavailable` logs a warning, any other error logs an exception, both retry after `XMPP_RECONCILE_RETRY_SECONDS`.

## Task Commits

1. **Task 1: rosters reconciled to the policy's friend pairs** - `e15f488` (feat)
2. **Task 2: MUCs and outcasts reconciled to public rooms and bans** - `cee31b4` (feat)
3. **Task 3: reconcile runs in the lifespan** - `38e006d` (feat)

## Probed ejabberd answer shapes (live, ejabberd 26.09.1, room created through the web)

Request body for both: `{"room": "room-<id>", "service": "conference.a.chat.test"}`.

`get_room_options` returned a flat JSON object with string values only (title and description are the two keys the reconcile reads):

```json
"\nset -e\ncd /Users/razmik.zakharyan/Desktop/Chat\ndocker compose up -d --build --wait backend 2>&1 | tail -5\nT=\"r$(date +%s)\"; B=\"http://localhost:8080/api/v1\"; J='Content-Type: application/json'; D=\"$(mktemp -d)\"\nfor s in a b; do curl -fsS -o /dev/null -H \"$J\" -d \"{\\\"email\\\":\\\"$T$s@chat.local\\\",\\\"username\\\":\\\"$T$s\\\",\\\"password\\\":\\\"recon-pass-1\\\"}\" \"$B/auth/register\" && curl -fsS -o /dev/null -c \"$D/$s\" -H \"$J\" -d \"{\\\"email\\\":\\\"$T$s@chat.local\\\",\\\"password\\\":\\\"recon-pass-1\\\"}\" \"$B/auth/login\" || { echo \"setup failed for $s\"; exit 1; }; done\ncurl -fsS -o /dev/null -b \"$D/a\" -H \"$J\" -d \"{\\\"username\\\":\\\"${T}b\\\"}\" \"$B/friend-requests/\"\nID=\"$(curl -fsS -b \"$D/b\" \"$B/friend-requests/\" | python3 -c 'import json, sys; print(json.load(sys.stdin)[0][\"id\"])')\"\ncurl -fsS -o /dev/null -b \"$D/b\" -X POST \"$B/friend-requests/$ID/accept\"\ndocker compose exec -T ejabberd ejabberdctl get_roster \"${T}a\" a.chat.test | grep -q \"${T}b@a.chat.test\" && echo \"ROSTER AFTER ACCEPT OK\"\ndocker compose exec -T ejabberd ejabberdctl delete_rosteritem \"${T}a\" a.chat.test \"${T}b\" a.chat.test\n! docker compose exec -T ejabberd ejabberdctl get_roster \"${T}a\" a.chat.test | grep -q \"${T}b@a.chat.test\" && echo \"DELETED OK\"\ndocker compose restart backend 2>&1 | tail -2\nok=\nfor i in $(seq 30); do if docker compose exec -T ejabberd ejabberdctl get_roster \"${T}a\" a.chat.test | grep -q \"${T}b@a.chat.test\"; then ok=$i; break; fi; sleep 1; done\ntest -n \"$ok\" && echo \"RESTORED after $ok s\"\ndocker compose logs backend --since 2m 2>&1 | grep -i \"reconcile\" | tail -5\n"
```

`get_room_affiliations` returned `[]` for a room with no affiliations, and after `set_room_affiliation ... outcast`:

```json
[{"affiliation":"outcast","jid":"p1795956318b@a.chat.test","reason":""}]
```

`muc_online_rooms` returned a list of bare room JIDs (`"room-60241@conference.a.chat.test"`); `process_rosteritems` returned `[{"contact": "<jid>", "user": "<jid>"}, ...]` with full JIDs (`name@a.chat.test`).

Test fixture beside each answer: `LIVE_ROOM_OPTIONS` in `backend/tests/test_services/test_xmpp_sync.py` is the same object (same keys, nesting and string types) with only `title` and `description` replaced via `room_options(title, description)`; `outcast_entry()` builds `{"affiliation", "jid", "reason"}` entries with the same keys; `muc_jid()` builds the bare room JIDs; `roster_item()` builds `{"user", "contact"}` with full JIDs.

## Decisions Made
- Domain filters read `xmpp_client.domain` and `xmpp_client.muc_domain`, the same values the client sends, instead of a second read of settings.
- A disabled XMPP client answers `None`; `online_rooms() or []` keeps the pass from crashing on it.

## Deviations from Plan

**1. [Rule 3 - Blocking/cleanup] One merged worker-exit callback**
- **Found during:** Task 3
- **Issue:** The plan asked for a second callback logging "Jabber reconcile stopped"; a second near-identical function duplicates `log_sweep_exit` (K008).
- **Fix:** Renamed it `log_worker_exit`; it logs "Worker <task name> stopped" for both tasks. No test or caller referenced the old name or text.
- **Files modified:** backend/app/core/lifespan.py
- **Commit:** 38e006d

**Total deviations:** 1 (naming of the exit log). **Impact:** none on behavior.

## Verification
- Mutation checks (K020): removing the domain filter, delete branch, add branch, ban clause, private-room guard, room-<digits> filter, stale-outcast branch, missing-outcast branch or destroy branch each fails at least one test in test_xmpp_sync.py.
- `uv run pytest -q`: 989 passed; ruff and mypy clean.
- Live check: accept wrote the roster item for two users who never logged in over XMPP; after a manual `delete_rosteritem` and `docker compose restart backend` the item was back after 2 s. A stale outcast left on a probe room by the shape probe was cleared by the startup pass with no error in the backend log.

## Issues Encountered
None.

## Next Phase Readiness
Plan 09-10 can rely on rosters and MUCs converging on the web data after any ejabberd outage.

## Self-Check: PASSED
