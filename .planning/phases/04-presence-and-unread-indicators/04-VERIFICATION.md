---
phase: 04-presence-and-unread-indicators
verified: 2026-11-28T14:35:00Z
status: human_needed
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
covered_digest: "v4:sha256:3d8c4e6e0ef234aa1f1305e5679a49876c199c53957e5ebae751e3c26bc22954"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Two tabs of user a and a watcher b on the compose stack (plan 04-06 human check 1): move the mouse in a's tab 1; leave both tabs untouched for more than 61 s; move the mouse in tab 2; close tab 1, then tab 2; reopen and reload a's tab"
    expected: "b sees online within 2 s; AFK never before 60 s and within 2 s after 61 s idle; online again within 2 s on tab 2 activity; still online after tab 1 closes; offline within 2 s after tab 2 closes; no offline flicker on reload"
    why_human: "Real browser timers, tab visibility and two live sockets; unit and ws tests use fake clocks and a Starlette client, so the 2 s bound across a real browser and nginx is only measured by the smoke script, not by a user"
  - test: "Right panel in a room with online, AFK and offline members (plan 04-06 human check 2)"
    expected: "Room info, Public or Private room, Owner with marker, Admins, Members (N) ordered online, AFK, offline then by name; a status change re-sorts at once; no colour needed to read any status"
    why_human: "Layout and live re-sorting of the virtualised list in a real browser"
  - test: "Visibility vs unread (plan 04-08 human check): tab 1 shown and scrolled up while b posts 3 messages; switch to tab 2 and b posts 2; minimise window, b posts 1, restore and switch back to tab 1"
    expected: "No count and title Chat for the visible open chat; tab 2 shows general (2) and (2) Chat; after restore general (3); showing tab 1 clears count and title in both tabs together"
    why_human: "Page Visibility and window minimise behave differently in real browsers than in jsdom"
  - test: "Sidebar and title across two tabs (plan 04-09 human check): a has two tabs on room other; b posts 3 messages in general (joined, not opened); a opens general in tab 1; a leaves general"
    expected: "Both tabs show general (3), also with the Public Rooms group collapsed, and title (3) Chat; opening in tab 1 clears both together; after leaving the room is gone and the title is Chat"
    why_human: "Cross-tab title and sidebar behaviour on the live stack with real sockets"
  - test: "Prohibition (judgment tier): no presence state or activity time is written to the database or session row"
    expected: "Reviewer confirms; verifier grep of backend/app/models and backend/migrations for presence, last_activity, last_seen found nothing and the tracker holds state only in process memory, but this is a non-authoritative LLM-judge verdict: unverified-prohibition, human review recommended"
    why_human: "Judgment-tier prohibition is never a silent pass"
---

# Phase 4: Presence and Unread Indicators Verification Report

**Phase Goal:** Users see who is online, AFK or offline, correctly across several tabs, and which rooms hold unread messages
**Verified:** 2026-11-28T14:35:00Z
**Status:** human_needed
**Re-verification:** No, initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | SC1: right panel shows visibility, owner, admins and members, each marked online, AFK or offline | VERIFIED | `frontend/src/components/RightPanel.tsx` renders "Public room"/"Private room", "Owner: " + PresenceMarker, Admins list (role != member, owner included), Members (N) Virtuoso; every row uses PresenceMarker with status from usePresenceStore, default offline; sort status rank then case-insensitive name then user_id. RightPanel.test.tsx passes. Layout check is human item 2 |
| 2 | SC2: online while either tab is in use, AFK only after more than 60 s idle in every tab, offline only after all tabs close | VERIFIED | `backend/app/realtime/presence.py`: status() is online if any counted tab last_activity within PRESENCE_IDLE_SECONDS (60), afk if counted tabs all older, offline only from _settle_offline 1 s after the last socket closed; reopen inside grace cancels the timer. idle_ms clamped 0..61000, last activity never moves backward, unreported tab counts idle after 5 s. 105 backend tests passed incl. test_presence.py fake-clock cases, test_activity.py ws cases, test_lifespan.py. Client: `frontend/src/ws/activity.ts` listeners and 5 s leading+trailing throttle, tests pass. Real two-browser run is human item 1 |
| 3 | SC3: another user sees each presence change within 2 s | VERIFIED | Online is published synchronously on the activity frame via Hub.publish_union (non-droppable); offline after 1 s grace; AFK at first 1 s sweep after threshold. lifespan runs the presence-sweep task, cancelled on shutdown (test_lifespan passes). 04-04 SUMMARY records ws_smoke through nginx online 0.001 s and offline 1.015 s (not re-run by verifier; stack is up and GET /api/v1/presence/ answers 401 unauthenticated through nginx). Sweep failure gap is WR-03 below |
| 4 | SC4: room with unread shows indicator next to its name, clears on open; browser tab title shows unread number | VERIFIED | Backend: advance_read_cursor (forward-only, least(seq, last_seq)), count_unread as a separate statement after UPDATE (K023), shared capped LATERAL, chat list returns last_read_seq and unread_count, read_state.updated published after commit to user:{id} (all tabs). Client: unread.ts patchers (own messages and open-visible chat not counted, cap 100, stale cursor ignored), events.ts wires message.created/deleted and read_state.updated, ChatPage effect sends read when visible and socket open and clears cache at once, Sidebar RoomLink shows (N)/(99+) also for rooms of collapsed groups, AppLayout sets document.title "(N) Chat" from summed counts. 171 frontend tests and 105 backend tests pass; tsc, biome, ruff clean. Browser visibility behaviour is human items 3 and 4 |

**Score:** 4/4 truths verified (0 present, behavior-unverified)

Plan truths spot-checked in code: --ws-ping-interval 20 --ws-ping-timeout 20 still in docker-compose.yml backend command; no JS or server heartbeat message in ws code (grep); presence.published map read by the REST snapshot through policy.can_see_presence (single predicate); joiner status published after member.joined (04-03, tests pass).

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/realtime/presence.py` | PresenceTracker + singleton | VERIFIED | 115 lines, real state machine, wired from ws.py (opened/activity/closed) and lifespan (run_sweeps) |
| `backend/app/services/presence.py`, `api/v1/endpoints/presence.py` | snapshot endpoint | VERIFIED | reads presence.published filtered by policy.can_see_presence; route live (401 without cookie) |
| `backend/app/repositories/chat_member.py`, `services/chat.py` | cursor, count, mark_read | VERIFIED | forward-only UPDATE, separate count, publish after commit |
| `backend/app/realtime/hub.py` | publish_union | VERIFIED | one frame per socket across topics, non-droppable |
| `frontend/src/ws/activity.ts` | listeners and throttle | VERIFIED | wired from socket.ts (start, onopen report, stop) |
| `frontend/src/state/presenceStore.ts` | map, snapshot with buffered replay | VERIFIED | fed by events.ts presence.changed and refreshPresence on open and own joins |
| `frontend/src/chats/unread.ts` | patchers, formatCount | VERIFIED | wired from events.ts, ChatPage, Sidebar, AppLayout |
| `frontend/src/components/RightPanel.tsx`, `PresenceMarker.tsx` | panel with markers | VERIFIED | mounted by AppLayout for /chats/:chatId |
| `scripts/ws_smoke.py`, `scripts/explain_plans.py` | smoke and plan checks | VERIFIED (exist) | not re-run; see WR-04 on plan-check coverage |

### Key Link Verification

| From | To | Via | Status |
|------|----|-----|--------|
| ws.py | presence.py | presence.opened / activity / closed (closed before hub.unregister) | WIRED |
| presence.py | hub.py | hub.publish_union | WIRED |
| lifespan.py | presence.py | create_task(run_sweeps, name="presence-sweep") | WIRED |
| ws.py | services/chat.py | Read frame to mark_read | WIRED |
| endpoints/presence.py | services/presence.py | presence_service.snapshot | WIRED |
| socket.ts | activity.ts, presenceStore.ts | startActivity, reportActivity in onopen, refreshPresence | WIRED |
| events.ts | presenceStore.ts, unread.ts | presence.changed, countUnreadArrival/Removal, applyReadState | WIRED |
| RightPanel.tsx | presenceStore.ts | usePresenceStore(byUser) | WIRED |
| AppLayout.tsx / Sidebar.tsx | unread.ts | formatCount on summed and per-room counts | WIRED |

### Data-Flow Trace (Level 4)

| Artifact | Data | Source | Real data | Status |
|----------|------|--------|-----------|--------|
| RightPanel markers | byUser | presence.changed stream + GET /api/v1/presence/ from tracker.published | yes | FLOWING |
| Sidebar "(N)" / title | chat.unread_count | GET /api/v1/chats/ LATERAL count + read_state.updated + message events | yes | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Backend presence, activity, read, snapshot, lifespan, policy, chats | `.venv/bin/python -m pytest tests/test_realtime tests/test_api/test_presence.py tests/test_services/test_chat.py tests/test_repositories/test_chat_member.py tests/test_core/test_lifespan.py tests/test_policy.py tests/test_api/test_chats.py` | 105 passed | PASS |
| Frontend ws, state, chats, RightPanel, Sidebar, AppLayout, ChatPage | `npx vitest run ...` | 11 files, 171 tests passed | PASS |
| Types and lint | tsc --noEmit, biome check src, ruff check app | clean | PASS |
| Snapshot route live through nginx | curl localhost:8080/api/v1/presence/ | 401 | PASS |

Behavior-dependent truths (grace cancel on reopen, sweep task cancelled on shutdown, stopActivity cancels trailing send, publish after commit, count after cursor move) each have a named passing test.

### Probe Execution

Step 7c: SKIPPED (no probe scripts declared by the phase).

### Requirements Coverage

| Requirement | Source Plan | Status | Evidence |
|-------------|-------------|--------|----------|
| PRES-01 | 04-03, 04-05, 04-06 | SATISFIED (room-member half; contacts half is Phase 7 per roadmap scope note) | snapshot + stream + marked member rows |
| PRES-02 | 04-01, 04-05, 04-06 | SATISFIED | any counted recent tab = online |
| PRES-03 | 04-01, 04-06 | SATISFIED | AFK only when all counted tabs idle more than 60 s |
| PRES-04 | 04-01, 04-06 | SATISFIED | offline only via grace after last socket closes |
| PRES-05 | 04-01, 04-03, 04-04, 04-05 | SATISFIED | sync publish, 1 s grace, 1 s sweep, join publish |
| UI-04 | 04-05, 04-06 | SATISFIED | right panel structure and markers |
| NOTF-01 | 04-02, 04-04, 04-07, 04-09 | SATISFIED | sidebar (N) from live counts |
| NOTF-03 | 04-02, 04-04, 04-07, 04-08 | SATISFIED | read on open, arrival, visible, reconnect |
| NOTF-04 | 04-02, 04-07, 04-09 | SATISFIED | title "(N) Chat" |

All 9 phase IDs appear in plan frontmatter and are Complete in REQUIREMENTS.md. No orphans: NOTF-02 is mapped to Phase 7 and PRES-01 split is documented.

### Anti-Patterns Found

TBD, FIXME, XXX scan over phase files: none. No stubs or hollow props found.

| File | Pattern | Severity | Impact |
|------|---------|----------|--------|
| `backend/app/realtime/presence.py:87-90` (WR-03, open in 04-REVIEW) | run_sweeps has no try/except; one sweep exception ends the task, test_a_crashed_sweep_is_logged pins "log and stay dead" | Warning | After one failure no user turns AFK or leaves the unreported state until restart; no known trigger |
| `backend/app/realtime/ws.py:69-78` (WR-01, WR-02) | read frames unthrottled; DB error in mark_read ends the socket | Warning | robustness only; client sends reads only when newest seq grows |
| `scripts/explain_plans.py` (WR-04) | EXPLAIN runs after the cursor was moved to 10400, worst case (cursor 0) not planned | Warning | K029 plan evidence is weaker than claimed |
| `frontend/src/state/presenceStore.ts` (IN-01) | failed snapshot after reconnect keeps stale statuses | Info | self-heals on next event or reconnect |

04-REVIEW-DISPOSITION.md records all 9 review findings as open (not triaged).

### Human Verification Required

See the five items in the frontmatter. Automated checks pass; the phase's own VALIDATION.md still lists these four manual checks as pending.

### Gaps Summary

No blocking gaps. Every roadmap success criterion and requirement is backed by code, wiring and passing tests. The phase is held at human_needed for the planned real-browser checks (multi-tab timing, visibility, layout) and the judgment-tier prohibition. Open review warnings WR-01 to WR-04 are robustness items worth triaging before release.

---

_Verified: 2026-11-28T14:35:00Z_
_Verifier: Claude (gsd-verifier)_
