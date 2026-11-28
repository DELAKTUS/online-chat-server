---
phase: 04-presence-and-unread-indicators
plan: 04
subsystem: testing
tags: [websocket, presence, unread, explain-analyze, nginx]

requires:
  - phase: 04-presence-and-unread-indicators
    provides: activity and read frames, presence.changed and read_state.updated events, count_unread and advance_read_cursor (plan 02), presence snapshot (plan 03)
provides:
  - ws_smoke.py checks for presence online and offline latency below 2 s through nginx, the presence snapshot, the unread count and the read frame
  - explain_plans.py plan checks for count_unread and advance_read_cursor on 10,500 messages
affects: [04-05 SPA presence and unread wiring, phase verification]

actuals:
  tokens: 900
  tasks: 2
  commits: 2
plan_head_before: 0de1d0d9dfa9e92ad15eb9f43265745b34a8807d
plan_head_after: fba815e2d84212aed63c1a5792d10236f30b8395

tech-stack:
  added: []
  patterns:
    - "next_presence filters presence.changed by user id so a socket's own AFK frame is never taken for another user's"

key-files:
  created: []
  modified:
    - scripts/ws_smoke.py
    - scripts/explain_plans.py

key-decisions:
  - "Offline latency is measured from the session logout that closes A's last socket with 4401, the same close path as a closed tab"
  - "The explain run's database check compares the messages count and the chat_members.last_read_seq sum before and after"

requirements-completed: [PRES-05, NOTF-01, NOTF-03]

coverage:
  - id: D1
    description: "Presence changes cross nginx to another user in under 2 s, online and offline"
    requirement: PRES-05
    verification:
      - kind: integration
        ref: "scripts/ws_smoke.py#presence online within 2 s, presence offline within 2 s"
        status: pass
    human_judgment: false
  - id: D2
    description: "GET /api/v1/presence/ lists an online co-member"
    requirement: PRES-05
    verification:
      - kind: integration
        ref: "scripts/ws_smoke.py#the snapshot lists A online"
        status: pass
    human_judgment: false
  - id: D3
    description: "A new message raises the chat list unread_count and a read frame clears it, with read_state.updated delivered"
    requirement: NOTF-01
    verification:
      - kind: integration
        ref: "scripts/ws_smoke.py#A2's socket got read_state.updated with unread_count 0"
        status: pass
    human_judgment: false
  - id: D4
    description: "Chat list unread counts, single-chat count and cursor UPDATE have index-driven plans on 10,500 messages and leave the database unchanged"
    requirement: NOTF-03
    verification:
      - kind: integration
        ref: "scripts/explain_plans.py (EXPLAIN OK, before/after counts equal 14|3)"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-11-28
status: complete
---

# Phase 4 Plan 04: Presence and Unread Smoke and Plan Checks Summary

**ws_smoke.py now measures presence online (0.001 s) and offline (1.015 s) latency, the presence snapshot and the unread-then-read cycle through nginx, and explain_plans.py proves the new unread queries use indexes on demo-sized data.**

## Performance

- **Duration:** 6 min
- **Completed:** 2026-11-28
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- B's socket receives presence.changed online for A right after A's activity frame and offline 1.015 s after A's last socket closes by session logout, both below 2 s through nginx.
- B's snapshot lists A online; B's message raises A's chat-list unread_count and A's read frame yields read_state.updated with unread_count 0 and a cleared chat list.
- count_unread uses the chat_members primary key plus a limited bitmap scan on uq_messages_chat_seq; advance_read_cursor uses pk_chat_members and chats_pkey. No Seq Scan on messages or chat_members, no temp written, Batches at most 1.
- The explain run left the database unchanged: messages count and last_read_seq sum were 14|3 before and after.

## Task Commits

1. **Task 1: Presence latency, snapshot, unread and read checks through nginx** - `872fab3` (feat)
2. **Task 2: Query plans for the unread count and the read cursor** - `fba815e` (test)

## Files Created/Modified
- `scripts/ws_smoke.py` - next_presence helper and the presence, snapshot, unread and read steps
- `scripts/explain_plans.py` - two new entries in the calls dict

## Decisions Made
None beyond the plan's recorded decisions.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
The "read cursor update" plan shows rows=0 because the capture run already advanced the cursor inside the same transaction, so EXPLAIN's re-execution matches no row. The plan is still the index-driven one (primary-key lookups on chat_members and chats); the final rollback undoes both runs.

## Known Stubs

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
Backend half of the phase is proven on the compose stack; the SPA plans can rely on the activity and read frames, the snapshot and unread counts.

## Self-Check: PASSED

- scripts/ws_smoke.py and scripts/explain_plans.py exist
- 872fab3 and fba815e are ancestors of HEAD
- ws_smoke.py ended with WS SMOKE OK; explain_plans.py ended with EXPLAIN OK, no FAIL lines
