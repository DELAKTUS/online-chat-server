---
phase: 04-presence-and-unread-indicators
reviewed: 2026-11-28T14:30:00Z
depth: standard
files_reviewed: 52
files_reviewed_list:
  - backend/app/api/v1/api.py
  - backend/app/api/v1/endpoints/chats.py
  - backend/app/api/v1/endpoints/presence.py
  - backend/app/core/config.py
  - backend/app/core/lifespan.py
  - backend/app/policy.py
  - backend/app/realtime/hub.py
  - backend/app/realtime/presence.py
  - backend/app/realtime/ws.py
  - backend/app/repositories/chat_member.py
  - backend/app/schemas/chat.py
  - backend/app/schemas/events.py
  - backend/app/schemas/presence.py
  - backend/app/services/chat.py
  - backend/app/services/presence.py
  - backend/app/services/room.py
  - backend/tests/conftest.py
  - backend/tests/test_api/test_chats.py
  - backend/tests/test_api/test_presence.py
  - backend/tests/test_api/test_room_membership.py
  - backend/tests/test_core/test_lifespan.py
  - backend/tests/test_openapi.py
  - backend/tests/test_policy.py
  - backend/tests/test_realtime/test_activity.py
  - backend/tests/test_realtime/test_presence.py
  - backend/tests/test_realtime/test_read.py
  - backend/tests/test_repositories/test_chat_member.py
  - backend/tests/test_services/test_chat.py
  - frontend/src/api/schema.d.ts
  - frontend/src/chats/unread.test.ts
  - frontend/src/chats/unread.ts
  - frontend/src/components/AppLayout.test.tsx
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/CreateRoomDialog.tsx
  - frontend/src/components/PresenceMarker.tsx
  - frontend/src/components/RightPanel.test.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/components/Sidebar.test.tsx
  - frontend/src/components/Sidebar.tsx
  - frontend/src/pages/ChatPage.test.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/state/chatStore.ts
  - frontend/src/state/presenceStore.test.ts
  - frontend/src/state/presenceStore.ts
  - frontend/src/ws/activity.test.ts
  - frontend/src/ws/activity.ts
  - frontend/src/ws/events.test.ts
  - frontend/src/ws/events.ts
  - frontend/src/ws/socket.test.ts
  - frontend/src/ws/socket.ts
  - scripts/explain_plans.py
  - scripts/ws_smoke.py
findings:
  critical: 0
  warning: 4
  info: 5
  total: 9
  necessity: 0
status: issues_found
---

# Phase 4: Code Review Report

**Reviewed:** 2026-11-28T14:30:00Z
**Depth:** standard
**Files Reviewed:** 52
**Status:** issues_found

## Summary

Reviewed presence tracking (tracker, hub fan-out, snapshot endpoint, activity reporting), unread counts (lateral count query, read cursor, WS `read` frame, client counters, tab title) and their tests and scripts. `ruff check`, `ruff format --check` and `biome check` pass. I traced the presence state machine (open, activity, sweep, close, grace, reconnect inside grace, second tab opening/closing) against the tracker code and found no state-machine bug. The read cursor update and the following count are separate statements (K023 holds), and the snapshot only exposes users that share a chat with the caller. No necessity findings were raised (rubric read; no guard in scope was provably impossible).

No critical issues. The four warnings are robustness gaps: an unthrottled DB-backed WS frame, an unguarded DB call in the receive loop, a sweep loop that dies for good on one exception, and a plan-check script that does not test the worst case it claims to.

## Warnings

### WR-01: `read` frames are not rate limited and each one opens a DB session

**File:** `backend/app/realtime/ws.py:69-78`
**Issue:** `typing` frames are throttled (`TYPING_RELAY_INTERVAL_SECONDS`) before any DB work, but a `read` frame goes straight to `chat_service.mark_read`: a new `SessionLocal()`, `can_read_chat` (1 query), the cursor UPDATE (1 query), plus a count (1 query) when the cursor moves. A signed-in client can send thousands of `read` frames per second for a chat it belongs to. The frames are processed one at a time per socket, but a handful of sockets can still keep the pool busy and starve REST requests. The browser client sends a read only when the newest seq grows, so legitimate traffic is low.
**Fix:** Remember the last seq acted on per (user, chat) in memory (or throttle like typing) and skip frames that do not move it forward:
```python
key = (connection.user_id, message.read.chat_id)
if message.read.seq <= connection.read_seen.get(key, 0):
    continue
connection.read_seen[key] = message.read.seq
```
Keep the map on `Connection` so it dies with the socket.

### WR-02: a DB error inside `mark_read` kills the WebSocket

**File:** `backend/app/realtime/ws.py:70-77`
**Issue:** `chat_service.mark_read` runs inside the receive loop with no guard. `run_after_commit` guards only the publish step. Any failure in `can_read_chat`, the UPDATE, `count_unread` or `commit` (pool timeout, connection reset, deadlock) propagates out of `websocket_endpoint`. The `finally` block runs, the socket closes with an error, and the client reconnects and re-fetches the chat list and presence. A single transient DB error therefore causes a full reconnect cycle for that user.
**Fix:** Catch around the per-frame work, log, and continue:
```python
try:
    async with SessionLocal() as db:
        await chat_service.mark_read(db, user_id=connection.user_id, chat_id=message.read.chat_id, seq=message.read.seq)
except SQLAlchemyError:
    logger.warning("Read cursor update failed", exc_info=True)
```
The client's local cursor is already advanced and the next reconnect or read re-syncs it.

### WR-03: one exception in a sweep permanently stops AFK and first-activity transitions

**File:** `backend/app/realtime/presence.py:87-90`, `backend/app/core/lifespan.py:13-24`
**Issue:** `run_sweeps` is a bare `while True` loop. If `sweep()` raises once (for example from `hub.publish_union` or serialization), the task ends. `log_sweep_exit` only logs it. Nothing restarts the task, so for the rest of the process lifetime no user ever turns AFK, tabs that never report never get marked, and presence shown to everyone is stuck. `test_a_crashed_sweep_is_logged` pins the "log and stay dead" behavior.
**Fix:** Keep the loop alive and drop the exit-logging callback:
```python
async def run_sweeps(self) -> None:
    while True:
        await asyncio.sleep(settings.PRESENCE_SWEEP_SECONDS)
        try:
            self.sweep()
        except Exception:
            logger.exception("Presence sweep failed")
```
Update the lifespan test to assert the loop keeps sweeping after a failure.

### WR-04: the plan check measures unread and cursor queries after the cursor was already moved

**File:** `scripts/explain_plans.py:164-196`
**Issue:** The script runs every repository call first (recording SQL), then runs `EXPLAIN (ANALYZE, BUFFERS)` on the recorded statements afterwards. The "read cursor update" call really executes its UPDATE and moves the probe's cursor in the 10,500-message room to 10400. The EXPLAIN phase therefore sees "chat list of a member" and "unread count of the 1,000-member room" with the cursor at 10400 (about 100 candidate rows), not at 0 (the worst case, with the lateral scan hitting the 100-row cap and the `IS DISTINCT FROM` filter). The EXPLAIN of the UPDATE also runs after the cursor moved, so it plans a no-match update. K029 asks for the plan on realistic data; this gate can pass while the worst case uses a bad plan.
**Fix:** Explain each statement right after capturing it (before any later call mutates state), or move "read cursor update" to the end and reset `last_read_seq` to 0 before the EXPLAIN loop. Add a second probe with cursor 0 for the unread count.

## Info

### IN-01: a failed presence snapshot leaves stale statuses after a reconnect

**File:** `frontend/src/state/presenceStore.ts:29-39`, `frontend/src/ws/socket.ts:60-65`
**Issue:** Presence events sent while the socket was down are lost. On reopen the only repair is `refreshPresence()`. If that one GET fails (network blip, 5xx), `replace` is skipped and `byUser` keeps the pre-disconnect statuses (someone who left shows "online") until the next reconnect or an event for that user. The test "leaves the map unchanged when the request fails" locks this in.
**Fix:** Retry once or twice with a short delay, or clear `byUser` to `{}` (everyone offline) when the reconnect refresh fails, so errors show as unknown rather than wrong.

### IN-02: Sidebar unread badge has no accessible meaning

**File:** `frontend/src/components/Sidebar.tsx:23`
**Issue:** The link reads "# room (3)". A screen reader announces "3" with no hint that it is an unread count. `PresenceMarker` handles this with an `sr-only` label; the badge does not.
**Fix:** `{chat.unread_count > 0 && <> ({formatCount(chat.unread_count)}<span className="sr-only"> unread</span>)</>}`

### IN-03: constants duplicated between client and server

**File:** `frontend/src/ws/activity.ts:3`, `frontend/src/chats/unread.ts:9,12`, `backend/app/repositories/chat_member.py:13`, `backend/app/core/config.py:37`
**Issue:** `MAX_IDLE_MS = 61000` mirrors `(PRESENCE_IDLE_SECONDS + 1) * 1000`. `UNREAD_CAP = 100` mirrors the backend `UNREAD_CAP`, and the literal `"99+"` is another copy of the same number. Changing a backend value silently breaks the client display or the AFK threshold.
**Fix:** Derive the label as `${UNREAD_CAP - 1}+`. For the others, serve the values from an endpoint or note the coupling beside both definitions (one line).

### IN-04: duplicated presence publish and duplicated test helpers

**File:** `backend/app/services/room.py:100-105`, `backend/app/realtime/presence.py:92-96`; `backend/tests/test_realtime/test_activity.py:14-48`, `backend/tests/test_api/test_presence.py:42-64`, `backend/tests/test_api/test_room_membership.py:19-26`
**Issue:** Building `PresenceChanged(presence=UserPresence(...))` exists in two places. `room_with`, `open_socket`, `send_activity`, `frame` and `next_event` are re-implemented in several test modules, while `test_read.py` and `test_chat.py` import the same helpers from `test_typing` (K010).
**Fix:** Give `PresenceTracker` a `publish_to(topic, user_id)` method used by `join_write_step`. Move the socket and room helpers to `tests/helpers.py` or `conftest.py`.

### IN-05: sleep-based synchronization in realtime tests

**File:** `backend/tests/test_api/test_room_membership.py:78`, `backend/tests/test_realtime/test_activity.py:133,150`
**Issue:** `asyncio.sleep(0.1)` is used to wait for the server to process an `activity` frame, and fixed sleeps are used to outlast a grace timer. On a loaded CI runner the 0.1 s wait can end before the frame is handled, which makes `test_an_active_joiner_shows_online_to_the_room` intermittent.
**Fix:** Wait on an observable effect instead, for example poll `presence.published` with a bounded timeout.

---

_Reviewed: 2026-11-28T14:30:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
