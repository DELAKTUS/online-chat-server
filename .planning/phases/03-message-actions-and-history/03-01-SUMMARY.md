---
phase: 03-message-actions-and-history
plan: 01
subsystem: api
tags: [fastapi, sqlalchemy, postgres, alembic, pydantic, replies]

requires:
  - phase: 02-realtime-room-chat
    provides: messages table, send path under the chat row lock, message.created event, hub
provides:
  - messages.reply_to_seq column with ck_messages_reply_to_seq (migration 0006)
  - Message.reply_to viewonly self-relationship joined on the reply's own chat_id
  - quote_snippet, MessageQuote and the shared Message shape (edited_at, reply_to_seq, reply_to, snippet)
  - one loader set and MessageRepository.get_loaded for every message read
  - send-path 422 for a reply_to_seq not yet allocated
affects: [03-02, 03-05, 03-08, message edit, message delete, history, resync]

actuals:
  tokens: 4700
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns:
    - "Live quote through a viewonly self-join, no copy of the original text"
    - "Snippet cut in one Python function, filled by an after-validator on a shared schema base"

key-files:
  created:
    - backend/migrations/versions/0006_add_messages_reply_to_seq.py
    - backend/tests/test_schemas/test_message.py
    - backend/tests/test_repositories/test_message.py
  modified:
    - backend/app/models/message.py
    - backend/app/schemas/message.py
    - backend/app/repositories/message.py
    - backend/app/services/message.py
    - backend/tests/test_api/test_messages.py
    - backend/tests/test_realtime/test_ws.py

key-decisions:
  - "Snippet is filled by a model_validator on a _WithSnippet base shared by Message and MessageQuote instead of computed_field, because mypy rejects computed_field over property and K025 forbids ignores"
  - "The reply_to_seq range 422 is raised in the service under the chat row lock, not the endpoint"
  - "A reply_to_seq in range whose row is gone is accepted and reads as reply_to null"

patterns-established:
  - "Every message read uses LOADERS from app/repositories/message.py; lazy=raise makes a missing loader an error"

requirements-completed: [MSG-03]

coverage:
  - id: D1
    description: "A reply is stored with reply_to_seq and POST answer and message.created carry the live quote (author, snippet)"
    requirement: MSG-03
    verification:
      - kind: integration
        ref: "backend/tests/test_realtime/test_ws.py#test_reply_carries_its_live_quote_in_the_answer_and_on_another_members_socket"
        status: pass
    human_judgment: false
  - id: D2
    description: "A deleted original leaves reply_to_seq and reads reply_to null in history; a gone in-range target is accepted"
    requirement: MSG-03
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_a_reply_keeps_reply_to_seq_and_reads_null_quote_once_the_original_is_gone"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_reply_to_a_row_that_is_gone_is_accepted_with_null_quote"
        status: pass
    human_judgment: false
  - id: D3
    description: "Out-of-range reply targets are refused (422 and DB CHECK) without side effects"
    requirement: MSG-03
    verification:
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_reply_to_a_seq_not_yet_allocated_answers_422_and_changes_nothing"
        status: pass
      - kind: integration
        ref: "backend/tests/test_api/test_messages.py#test_database_refuses_reply_to_seq_outside_one_to_seq_minus_one"
        status: pass
    human_judgment: false
  - id: D4
    description: "quote_snippet rule (first non-blank line, code-point cut at 100) and one SELECT per history page"
    requirement: MSG-03
    verification:
      - kind: unit
        ref: "backend/tests/test_schemas/test_message.py#test_snippet_counts_code_points_and_cuts_after_100"
        status: pass
      - kind: integration
        ref: "backend/tests/test_repositories/test_message.py#test_a_page_with_replies_is_one_select"
        status: pass
    human_judgment: false

duration: 4min
completed: 2026-11-28
commits: 2
plan_head_before: 78745113898038c6d79616c66e638262231e9837
plan_head_after: 7fa8a902f20db1b10ea11df1b5fd207a4fa9882c
status: complete
---

# Phase 3 Plan 01: Reply storage and live quote Summary

**Replies stored as messages.reply_to_seq with a DB CHECK, read through a viewonly self-join so every history, resync, POST and message.created payload carries the live quote (author, 100-code-point snippet) or the deleted marker, in one SELECT per page**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T02:27:11Z
- **Completed:** 2026-11-28T02:30:39Z
- **Tasks:** 2
- **Files modified:** 9 (3 created, 6 modified)

## Accomplishments
- Migration 0006 adds `reply_to_seq` and `ck_messages_reply_to_seq` (no FK, no index); `test_migrations_match_models` passes.
- `Message.reply_to` joins on the reply's own chat_id, so a quote can never cross chats; `lazy="raise"` turns a missing loader into an error.
- `send` refuses `reply_to_seq >= seq` under the chat lock with 422 and rolls back the allocated seq; after commit it reloads with `get_loaded` so the 201 body and `message.created` are identical.
- One `LOADERS` tuple serves `get_page` and `get_loaded`; a page with replies, a deleted original and a deleted original author is one SELECT.
- Full backend suite: 274 passed; ruff and mypy clean.

## Task Commits

1. **Task 1: Tracer part 1, reply stored and live quote in every answer** - `c23bb1c` (feat)
2. **Task 2: Reply refusals, snippet rule, one SELECT per page** - `7fa8a90` (test)

**Plan metadata:** docs commit follows (SUMMARY, STATE, ROADMAP).

## Files Created/Modified
- `backend/migrations/versions/0006_add_messages_reply_to_seq.py` - column and CHECK
- `backend/app/models/message.py` - `reply_to_seq`, viewonly `reply_to`, CHECK in table args
- `backend/app/schemas/message.py` - `quote_snippet`, `_WithSnippet`, `MessageQuote`, extended `Message`, `MessageCreate.reply_to_seq`
- `backend/app/repositories/message.py` - `LOADERS`, `get_loaded`
- `backend/app/services/message.py` - range check, reload before publish
- `backend/tests/test_api/test_messages.py`, `test_realtime/test_ws.py`, `test_schemas/test_message.py`, `test_repositories/test_message.py` - coverage above

## Decisions Made
- Snippet via after-validator on a shared base (see deviation 1); the cut rule exists only in `quote_snippet`.
- D-14 attachment-only quote left for Phase 5 as planned; no code for it.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] computed_field replaced by an after-validator**
- **Found during:** Task 1 (mypy)
- **Issue:** `@computed_field` over `@property` (and over `cached_property`) fails mypy `prop-decorator`; the only fix is an inline ignore or a global error-code disable, both forbidden by K025.
- **Fix:** `_WithSnippet` base with `snippet: str = ""` filled by `model_validator(mode="after")`, plus `json_schema_serialization_defaults_required=True` so `snippet` stays required in the OpenAPI output. `MessageQuote` overrides `text` with `Field(exclude=True)`. Verified via `app.openapi()`: Message requires snippet; MessageQuote exposes snippet, seq, author_id, author and no text.
- **Files modified:** backend/app/schemas/message.py
- **Verification:** mypy clean, wire tests pass
- **Committed in:** c23bb1c

**2. [Process] Task 2 RED phase not observed**
- **Found during:** Task 2
- **Issue:** The tracer already implemented the behavior, so the new tests passed on first run.
- **Fix:** Proved falsifiability per K020 by mutation: dropping the reply_to loader, changing `>=` to `>` in the service, and dropping the snippet ellipsis each failed the matching test; files restored with `git checkout`.
- **Committed in:** 7fa8a90

**3. [Test fixture] SELECT-only statement counter**
- **Issue:** the savepoint-joined `db` fixture emits a SAVEPOINT after commit, which a raw statement count included.
- **Fix:** the listener records only statements starting with SELECT.

---

**Total deviations:** 3 (1 blocking fix, 2 test-process notes)
**Impact on plan:** none on behavior or wire shape.

## Issues Encountered
None beyond the deviations.

## Known Stubs
None.

## Threat Flags
None. T-03-01 (same-chat join), T-03-02 (live quote, null for a gone original) and T-03-03 (ge=1, service range check, DB CHECK) are implemented and tested.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- The shared message shape is in place for edit, delete and resync plans; `get_loaded` is the reload to reuse.
- The frontend generated types are not regenerated here; plan 05 closes the tracer in the SPA.

## Self-Check: PASSED

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*
