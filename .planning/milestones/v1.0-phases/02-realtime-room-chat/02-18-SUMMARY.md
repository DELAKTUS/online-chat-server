---
phase: 02-realtime-room-chat
plan: 18
subsystem: api
tags: [fastapi, sqlalchemy, postgres, pagination, search]

requires:
  - phase: 02-realtime-room-chat
    provides: rooms, room_bans and chat_members tables, RoomService, policy module
provides:
  - GET /api/v1/rooms/ public catalog in PaginatedResponse[CatalogRoom]
  - RoomRepository.list_public and count_public over one escaped filter
  - RoomBanRepository.banned_chat_ids and policy.banned_room_ids
  - ChatMemberRepository.count_by_chats and member_chat_ids
affects: [02-room-join, 02-room-moderation, frontend-room-catalog]

actuals:
  tokens: 9000
  tasks: 1
  commits: 2
plan_head_before: 2294a461c06870a902d689aac96025c631c56226
plan_head_after: 56888d776f8b9f9eff46e8b69266af0cefd51027

tech-stack:
  added: []
  patterns: [one batched read per page for counts and per-user flags, icontains with autoescape]

key-files:
  created: [backend/app/repositories/room_ban.py]
  modified:
    - backend/app/repositories/room.py
    - backend/app/repositories/chat_member.py
    - backend/app/policy.py
    - backend/app/schemas/room.py
    - backend/app/services/room.py
    - backend/app/api/v1/endpoints/rooms.py
    - backend/tests/test_api/test_rooms.py
    - backend/tests/test_policy.py

key-decisions:
  - "Catalog row is built from the Room schema dump plus member_count, is_member, is_banned, since CatalogRoom fields are required"
  - "Empty page ids still run the three batched reads; an empty IN list is valid and a guard would add a branch nothing needs"

requirements-completed: [ROOM-02, ROOM-03, ROOM-04]

duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 02 Plan 18: Public room catalog Summary

**Public room catalog with case-insensitive literal search, exact member counts and per-caller member and banned flags in the standard paginated envelope**

## Performance

- **Duration:** 4 min
- **Tasks:** 1
- **Files modified:** 9

## Accomplishments
- `GET /api/v1/rooms/` lists only public rooms ordered by name then chat_id, with `q` (max 100, trimmed, % and _ literal) over name and description, and skip/limit validation.
- Each page costs five queries regardless of size: page, total, grouped member count, caller memberships, caller bans.
- `policy.banned_room_ids` is the batched ban read for the page's chat ids.

## Task Commits

1. **Task 1 RED: failing catalog tests** - `2862d83` (test)
2. **Task 1 GREEN: catalog implementation** - `56888d7` (feat)

## Files Created/Modified
- `backend/app/repositories/room_ban.py` - RoomBanRepository with banned_chat_ids
- `backend/app/repositories/room.py` - list_public and count_public sharing one filter
- `backend/app/repositories/chat_member.py` - count_by_chats, member_chat_ids
- `backend/app/policy.py` - banned_room_ids
- `backend/app/schemas/room.py` - CatalogRoom
- `backend/app/services/room.py` - list_catalog
- `backend/app/api/v1/endpoints/rooms.py` - GET /
- `backend/tests/test_api/test_rooms.py`, `backend/tests/test_policy.py` - behavior tests

## K020 mutation proofs

| Mutation | Result |
|----------|--------|
| Visibility filter replaced by a no-op | test_catalog_lists_public_rooms_by_name_and_never_a_private_one failed |
| `autoescape=True` removed from name and description | search case `50%` failed |
| Member count skips the owner (role != admin) | test_member_count_includes_the_owner_and_each_joined_member failed |
| Ban read drops the user filter | test_banned_room_ids_are_the_callers_bans_among_the_given_chats failed |

Removing autoescape from the name column alone stayed green because the `50%` and `a_b` fixtures match on description; both columns must be mutated together.

## Decisions Made
See key-decisions.

## Deviations from Plan

None - plan executed exactly as written. RED commit also carried a bare `RoomBanRepository` so the tests fail on behavior instead of an import error.

## Issues Encountered
None. Full backend suite: 213 passed; ruff and mypy clean.

## Known Stubs
None.

## Threat Flags
None. T-02-13 mitigated (public filter in the single query, test asserts a private room never appears with or without q); T-02-14 mitigated (autoescape, q max 100, limit max 100, grouped count per page).

## User Setup Required
None.

## Next Phase Readiness
Plan 09 should EXPLAIN-check list_public, count_by_chats, member_chat_ids and banned_chat_ids. Catalog ban flag is ready for the join refusal plan.

## Self-Check: PASSED
