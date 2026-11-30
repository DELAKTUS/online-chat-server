---
phase: 09-jabber-client-access
plan: 07
subsystem: backend
tags: [xmpp, ejabberd, muc, rooms, bans, smoke]
requires:
  - phase: 09-jabber-client-access
    provides: "xmpp_client.create_room, destroy_room, set_room_option, set_affiliation, the xmpp_calls fixture and the MUC service config (plans 02, 05)"
provides:
  - "Every public web room is a persistent MUC room-<chat_id>@conference.a.chat.test with the web name and description, created after the commit"
  - "Rename, description change, visibility change and delete keep the MUC in step; a room made public again outcasts its banned users"
  - "A web room ban or removal makes the user an outcast; an unban sets the affiliation back to none"
  - "RoomBanRepository.banned_usernames_by_room reads bans for many rooms in one query"
  - "smoke MUC checks: disco name, joins with real JIDs, unchanged member count, refused room creation, rename, refused invitation, removal and refused rejoin"
affects: [09-09, 09-10]
actuals:
  tokens: 6913
  tasks: 3
  commits: 4
plan_head_before: 832c4784267333ac6349fce2f385c92e59ef0652
plan_head_after: cc0d65ab94ecf5ab78a90757c46b7c2f6e7315a2
tech-stack:
  added: []
  patterns:
    - "one run_after_commit per ejabberd call so a failing call never skips the next"
    - "MUC calls only for public rooms; visibility is read into a local before the commit"
key-files:
  created:
    - backend/tests/test_services/test_room_moderation.py
  modified:
    - backend/app/services/room.py
    - backend/app/services/room_moderation.py
    - backend/app/repositories/room_ban.py
    - backend/tests/test_services/test_room.py
    - xmpp/client/chat_xmpp/smoke.py
key-decisions:
  - "The create hook lives in the create_write_step after-commit work, so the Phase 8 seed creates the MUC for general when it runs that work"
  - "A rename or description change makes one set_room_option call each, only for the field that changed"
requirements-completed: [XMPP-03]
duration: 16min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "A public room created on the web becomes a MUC found by its web name; a private room creates none; joining it adds no web member; a Jabber client cannot create a room"
    requirement: XMPP-03
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_room.py"
        status: pass
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: muc checks"
        status: pass
    human_judgment: false
  - id: D2
    description: "Rename, description, visibility change and delete update the MUC; a room made public again outcasts banned users; every hook failing leaves PUT 200 and DELETE 204"
    requirement: XMPP-03
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_room.py"
        status: pass
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: rename check"
        status: pass
    human_judgment: false
  - id: D3
    description: "A web room ban or removal throws the user out of the MUC and keeps them out, an unban clears the outcast, and an occupant's mediated invitation is refused with not-allowed"
    requirement: XMPP-03
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_room_moderation.py"
        status: pass
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: invitation, removal and rejoin checks"
        status: pass
    human_judgment: false
---

# Phase 9 Plan 07: Public rooms as MUCs Summary

**Public web rooms mirrored as persistent ejabberd MUC rooms, kept in step through rename, visibility change, delete and ban after each commit, proven by service tests and a live smoke with two Jabber clients.**

## Performance

- **Duration:** 16 min
- **Started:** 2026-11-29T12:28:00Z
- **Completed:** 2026-11-29T12:44:00Z
- **Tasks:** 3
- **Files modified:** 6

## Accomplishments

- `RoomService.create_write_step` creates the MUC for a public room in its after-commit work; private rooms create none.
- `update_settings` destroys the MUC on public to private, creates it with the new name and description on private to public (then one outcast per banned username from one batched query), and changes only the title or description option otherwise. `delete_write_step` destroys the MUC of a public room.
- `RoomModerationService.remove_member` sets the outcast affiliation in a public room; `unban` sets it back to `none`.
- The smoke shows a Jabber client finding the room by web name, joining with real JIDs visible, the catalog member count unchanged, a new address refused, the rename visible in disco, a mediated invitation refused with not-allowed and never delivered, a web ban removing the user from the MUC, and the rejoin refused.

## Task Commits

1. **Task 1: public room creates a MUC** - `8fe9740` (feat)
2. **Task 2: rename, visibility and delete keep the MUC in step** - `9c41be9` (feat)
3. **Task 3: ban becomes outcast, unban clears it** - `cc0d65a` (feat)

`commits: 4` is the measured count between the plan head and HEAD; it includes `1197bf3`, a docs commit another session made on the same branch.

## Files Created/Modified

- `backend/app/services/room.py` - MUC create, update, destroy in create, update_settings and delete after-commit work
- `backend/app/services/room_moderation.py` - outcast after a room ban, none after an unban
- `backend/app/repositories/room_ban.py` - `banned_usernames_by_room`, one query for many rooms
- `backend/tests/test_services/test_room.py` - MUC create, update and delete tests with the repository query test
- `backend/tests/test_services/test_room_moderation.py` - outcast and unban hook tests
- `xmpp/client/chat_xmpp/smoke.py` - MUC checks

## Decisions Made

- The MUC create call sits in `create_write_step`'s after-commit work, so the Phase 8 seed gets it by running that work.
- Each ejabberd call gets its own `run_after_commit` so one failing call never skips the next.

## Deviations from Plan

None - plan executed exactly as written. The smoke tests the join presence by "not an error" rather than `type == "available"`, because slixmpp reports a presence carrying `<show>chat</show>` as type `chat`.

## Issues Encountered

None.

## Verification

- `uv --directory backend run pytest -q`: 976 passed; `ruff check .` and `mypy app` clean.
- `docker compose run --rm --build xmpp-smoke`: `XMPP SMOKE OK`, including every muc line.
- Mutation checks: dropping each visibility check, the name and description branches, the outcast loop, the destroy calls and the unban call each failed a test.

## Known Stubs

None.

## Threat Flags

None.

## Next Phase Readiness

Plan 09 can reconcile MUC state with `banned_usernames_by_room`; a rename made while ejabberd is down keeps the old title until that reconcile (flagged assumption in the plan).

## Self-Check: PASSED
