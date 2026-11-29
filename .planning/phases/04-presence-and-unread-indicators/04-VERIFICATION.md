---
phase: 04-presence-and-unread-indicators
verified: 2026-11-29T08:02:00Z
status: passed
score: 4/4 must-haves verified
covered_files:
  - .planning/phases/04-presence-and-unread-indicators/04-01-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-01-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-02-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-02-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-03-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-03-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-04-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-04-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-05-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-05-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-06-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-06-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-07-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-07-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-08-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-08-SUMMARY.md
  - .planning/phases/04-presence-and-unread-indicators/04-09-PLAN.md
  - .planning/phases/04-presence-and-unread-indicators/04-09-SUMMARY.md
  - backend/app/api/v1/endpoints/presence.py
  - backend/app/policy.py
  - backend/app/realtime/hub.py
  - backend/app/realtime/presence.py
  - backend/app/realtime/ws.py
  - backend/app/repositories/chat_member.py
  - backend/app/services/chat.py
  - backend/app/services/presence.py
  - frontend/src/chats/unread.ts
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/PresenceMarker.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/components/Sidebar.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/state/presenceStore.ts
  - frontend/src/ws/activity.ts
  - frontend/src/ws/events.ts
  - frontend/src/ws/socket.ts
covered_digest: "v4:sha256:c5c643285151cbfa5f0e7d530fc742e0d9fe5b92032f71093c11f4d75420e7e3"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: human_needed
  previous_score: 4/4
  gaps_closed: []
  gaps_remaining: []
  regressions: []
---

# Phase 4: Presence and Unread Indicators Verification Report

**Phase Goal:** Users see who is online, AFK or offline, correctly across several tabs, and which rooms hold unread messages
**Verified:** 2026-11-29T08:02:00Z
**Status:** passed
**Re-verification:** Yes. The previous report (human_needed, 2026-11-28) went stale because Phases 5, 6 and 7 edited covered files. The must-haves were re-checked against the current code, and the five human items were closed by UAT.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | SC1: right panel shows visibility, owner, admins and members, each marked online, AFK or offline | VERIFIED | `frontend/src/components/RightPanel.tsx` still renders "Public room"/"Private room", "Owner:" with PresenceMarker, an Admins list (role != member), and Members (N) in a Virtuoso list. Every row uses PresenceMarker with status from `usePresenceStore`, defaulting to offline. Sort is status rank, then username, then user_id. `PresenceMarker.tsx` shows a glyph plus a text suffix (online is sr-only, AFK and offline are visible text), so no colour is needed. Phase 6 and 7 additions (Manage room, MemberMenu, dialog branch with "Members (2)") sit beside this and do not change it. RightPanel tests pass. UAT 2 passed in Chrome. |
| 2 | SC2: online while either tab is in use, AFK only after more than 60 s idle in every tab, offline only after all tabs close | VERIFIED | `backend/app/realtime/presence.py` is unchanged in logic. `status()` is online if any counted tab has activity within `PRESENCE_IDLE_SECONDS` (60), afk if all counted tabs are older, and offline only from `_settle_offline`, which runs after `PRESENCE_OFFLINE_GRACE_SECONDS` (1 s) once the last socket closed. A reopen inside the grace cancels the timer. `idle_ms` is clamped to 0..61000. `ws.py` still calls `presence.opened` after accept, `presence.activity` on Activity frames, and `presence.closed` in `finally` before `hub.unregister`. Phase 7 added `presence.hidden` (frozen dialogs), which only removes frozen-dialog topics from a publish and does not touch the status rules. Client `ws/activity.ts` keeps its listeners, 5 s leading and trailing throttle, and 61 s cap, and is started and stopped from `socket.ts`. UAT 1 passed in Chrome: AFK 60,967 ms after the last input, offline 1,012 ms after the last tab closed, no offline flicker on reload. |
| 3 | SC3: another user sees each presence change within 2 s | VERIFIED | `_emit_if_changed` publishes synchronously on the activity frame through `Hub.publish_union` (non-droppable). Offline settles after 1 s. AFK is caught by the 1 s sweep. `run_sweeps` now wraps `sweep()` in try/except with `logger.exception` (WR-03 fix, commit 5741887), so one failed sweep no longer stops the task. `docker-compose.yml` still has `--ws-ping-interval 20 --ws-ping-timeout 20`, and there is no app-level heartbeat or timer in the ws code. UAT 1 measured the bounds above on a fresh compose build of HEAD. |
| 4 | SC4: room with unread shows an indicator by its name that clears on open; the browser tab title shows the unread number | VERIFIED | Backend: `advance_read_cursor` is a forward-only UPDATE with `least(seq, last_seq)`. `count_unread` is a separate statement after it (K023). `ChatService.mark_read` checks `policy.can_read_chat`, commits, then publishes `ReadStateUpdated` to `user:{id}` after commit, so every tab of the reader gets it. The chat list carries `last_read_seq` and `unread_count` from one capped LATERAL (cap 100). Client: `chats/unread.ts` patchers (own messages and visible open chat not counted, cap with "99+", stale cursor ignored). `events.ts` wires message.created, message.deleted and read_state.updated. The `ChatPage.tsx` effect sends a read frame and clears the cache when the chat is visible, the socket is open and the newest seq is past the cursor. `Sidebar.tsx` ChatLink shows "(N)", and rooms of collapsed groups with unread are still listed. `AppLayout.tsx` sets `document.title` to "(N) Chat" from the summed counts and resets to "Chat". UAT 3 and 4 passed, covering shown, hidden and minimised tabs and two tabs of one user. |

**Score:** 4/4 truths verified (0 present, behavior-unverified)

Behavior-dependent truths each have a named passing test in the focused runs below (grace cancel on reopen, sweep recovery, stopActivity cancels the trailing send, publish after commit, count after cursor move) and a matching UAT result.

### Prohibition (judgment tier)

No presence state or activity time is written to the database or session row: VERIFIED by judgment, now also human-confirmed. A grep for `presence|last_activity|last_seen|idle` over `backend/app/models` and `backend/migrations` finds nothing. `PresenceTracker` keeps `tabs`, `published`, `last_topics`, `pending_offline` and `hidden` in process memory only. UAT 5 (database diff, no presence writes) passed, which resolves the unverified-prohibition flag.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/realtime/presence.py` | tracker, singleton, sweeps | VERIFIED | real state machine; wired from ws.py and the lifespan sweep task |
| `backend/app/services/presence.py`, `api/v1/endpoints/presence.py` | snapshot endpoint | VERIFIED | reads `presence.published`, filters through `policy.can_see_presence`, drops frozen dialogs (Phase 7); route answers 401 without a cookie on the live stack |
| `backend/app/repositories/chat_member.py`, `services/chat.py` | cursor, count, mark_read | VERIFIED | forward-only update, separate count, publish after commit |
| `backend/app/realtime/hub.py` | publish_union | VERIFIED | one frame per socket across topics, non-droppable |
| `backend/app/policy.py` | can_see_presence | VERIFIED | single predicate used by the snapshot |
| `frontend/src/ws/activity.ts`, `state/presenceStore.ts`, `chats/unread.ts` | client logic | VERIFIED | wired from socket.ts, events.ts, ChatPage, Sidebar, AppLayout |
| `frontend/src/components/RightPanel.tsx`, `PresenceMarker.tsx` | panel with markers | VERIFIED | mounted by AppLayout for /chats/:chatId |
| `scripts/ws_smoke.py`, `scripts/explain_plans.py` | smoke and plan checks | VERIFIED (exist) | not re-run here; the smoke script targets the in-network host `web` |

### Key Link Verification

| From | To | Via | Status |
|------|----|-----|--------|
| ws.py | presence.py | opened / activity / closed (closed before hub.unregister) | WIRED |
| presence.py | hub.py | hub.publish_union | WIRED |
| ws.py | services/chat.py | Read frame to mark_read, with one retry on SQLAlchemyError | WIRED |
| endpoints/presence.py | services/presence.py | presence_service.snapshot | WIRED |
| socket.ts | activity.ts, presenceStore.ts | startActivity, reportActivity and refreshPresence in onopen | WIRED |
| events.ts | presenceStore.ts, unread.ts | presence.changed, countUnreadArrival/Removal, applyReadState | WIRED |
| RightPanel.tsx, Sidebar.tsx | presenceStore.ts | usePresenceStore(byUser) | WIRED |
| AppLayout.tsx, Sidebar.tsx | unread.ts | formatCount on summed and per-chat counts | WIRED |

### Data-Flow Trace (Level 4)

| Artifact | Data | Source | Real data | Status |
|----------|------|--------|-----------|--------|
| RightPanel markers | byUser | presence.changed stream plus GET /api/v1/presence/ from tracker.published | yes | FLOWING |
| Sidebar "(N)" and title | chat.unread_count | GET /api/v1/chats/ LATERAL count plus read_state.updated and message events | yes | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Backend presence, ws, chat service, chat_member repo, lifespan, policy | `backend/.venv/bin/python -m pytest backend/tests/test_realtime backend/tests/test_api/test_presence.py backend/tests/test_services/test_chat.py backend/tests/test_repositories/test_chat_member.py backend/tests/test_core/test_lifespan.py backend/tests/test_policy.py` | 155 passed | PASS |
| Frontend ws, state, chats, RightPanel, Sidebar, AppLayout, ChatPage | `vitest run --root frontend` over those paths | 12 files, 274 tests passed | PASS |
| Snapshot route on live stack | `curl http://localhost:8084/api/v1/presence/` | 401 | PASS |
| Full suites on HEAD (reported by the orchestrator) | pytest, vitest, ruff, mypy, biome, build | 821 and 510 passed, lint and build exit 0 | PASS (not re-run) |

Note: a first vitest run with relative path filters also matched `.claude/worktrees/phase-05` copies and failed there (jsdom not set up). That is a filter artifact; the rerun with absolute paths is clean.

### Probe Execution

Step 7c: SKIPPED (no probe scripts declared by the phase).

### Requirements Coverage

| Requirement | Source Plan | Status | Evidence |
|-------------|-------------|--------|----------|
| PRES-01 | 04-03, 04-05, 04-06 | SATISFIED (room-member half; contacts half delivered by Phase 7 per the roadmap scope note) | snapshot, stream and marked member rows; Phase 7 reuses the same tracker for contacts |
| PRES-02 | 04-01, 04-05, 04-06 | SATISFIED | any counted recent tab means online |
| PRES-03 | 04-01, 04-06 | SATISFIED | AFK only when all counted tabs are idle more than 60 s |
| PRES-04 | 04-01, 04-06 | SATISFIED | offline only through the grace after the last socket closes |
| PRES-05 | 04-01, 04-03, 04-04, 04-05 | SATISFIED | synchronous publish, 1 s grace, 1 s sweep, join publish; UAT latencies within 2 s |
| UI-04 | 04-05, 04-06 | SATISFIED | right panel structure and markers |
| NOTF-01 | 04-02, 04-04, 04-07, 04-09 | SATISFIED | sidebar (N) from live counts |
| NOTF-03 | 04-02, 04-04, 04-07, 04-08 | SATISFIED | read on open, arrival, visibility and reconnect |
| NOTF-04 | 04-02, 04-07, 04-09 | SATISFIED | title "(N) Chat" |

All 9 phase IDs appear in plan frontmatter and are marked Complete in REQUIREMENTS.md. No orphans: NOTF-02 and the contacts half of PRES-01 map to Phase 7.

### Anti-Patterns Found

TBD, FIXME and XXX scan over the covered implementation files: none. No stubs or hollow props.

| File | Pattern | Severity | Impact |
|------|---------|----------|--------|
| `backend/app/realtime/ws.py` (WR-01) | read frames are not rate limited; each opens a DB session | Warning, disposition skipped | robustness only; the client sends a read only when the newest seq grows; DB errors are now retried once and then close the socket with 1011 (WR-02 fixed) |
| `frontend/src/state/presenceStore.ts` (IN-01) | a failed snapshot after reconnect keeps stale statuses | Info, open | self-heals on the next event or reconnect |
| IN-02 to IN-05 | unread badge accessible name, duplicated constants, duplicated publish and test helpers, sleep-based sync in tests | Info, open | no goal impact |

04-REVIEW-DISPOSITION.md: WR-02, WR-03 and WR-04 fixed; WR-01 skipped; IN-01 to IN-05 open. The code review was not repeated, since no Phase 4 task commits landed after it.

### Human Verification Required

None open. 04-UAT.md is complete with 5 of 5 passed and 0 issues, run in Chrome on a fresh compose build of HEAD.

### Gaps Summary

No gaps. All four roadmap success criteria and all nine requirement IDs are backed by current code, wiring, passing tests and a passing UAT. The Phase 5, 6 and 7 edits to the covered files add features (frozen-dialog presence filtering, dialog right panel, contacts) without changing the Phase 4 behaviour.

---

_Verified: 2026-11-29T08:02:00Z_
_Verifier: Claude (gsd-verifier)_
