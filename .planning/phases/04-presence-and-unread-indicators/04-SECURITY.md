---
phase: "4"
slug: "presence-and-unread-indicators"
status: verified
# threats_open = count of OPEN threats at or above workflow.security_block_on severity (the blocking gate)
threats_open: 0
asvs_level: 1
created: "2026-11-28"
---

# Phase 4 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

The plans name each boundary and describe it; they do not classify the data that crosses it, so that column is empty.

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| browser tab -> /ws activity frame | idle_ms is untrusted client input | — |
| tracker -> other users' sockets | presence of one user is sent to other users | — |
| browser tab -> /ws read frame | chat_id and seq are untrusted client input | — |
| server -> the reader's sockets | read state of one user | — |
| client -> GET /api/v1/presence/ | authenticated request for other users' status | — |
| join -> room members | the joiner's status is shown to the room | — |
| smoke and explain scripts -> compose database | scripts write test data into the reviewer's local database | — |
| server events and snapshot -> DOM | usernames and statuses are rendered in the panel | — |
| browser events -> activity frames | page interaction drives frames sent to the server | — |
| member data -> DOM | usernames rendered in the panel | — |
| server events -> chat-list cache | counts change from event payloads | — |
| ChatPage -> /ws read frame | the tab tells the server what the user has seen | — |
| chat-list cache -> DOM and document.title | room names and counts are rendered | — |

---

## Threat Register

The Mitigation column holds the evidence found for each threat: file and line, or the search that shows the control. T-04-SC is the supply-chain row that every plan carries.

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-04-01 | Spoofing | Activity frame idle_ms | low | mitigate | `backend/app/realtime/ws.py:67` passes the socket's own `connection` to `presence.activity`, so a frame changes only its own user. `backend/app/realtime/presence.py:38` clamps the value: `min(max(idle_ms, 0), (settings.PRESENCE_IDLE_SECONDS + 1) * 1000)`, with `PRESENCE_IDLE_SECONDS = 60` at `backend/app/core/config.py:37`. `backend/app/realtime/ws.py:63-65` skips a frame that fails validation. | closed |
| T-04-02 | Information disclosure | presence.changed audience | high | mitigate | `backend/app/realtime/presence.py:92-96` publishes through `hub.publish_union(self.topics_of(user_id), …)`. `topics_of` (`presence.py:70-74`) reads only `connection.topics`, which the server sets. Test: `backend/tests/test_realtime/test_activity.py:87` `test_a_user_sharing_no_chat_receives_nothing`. | closed |
| T-04-03 | Denial of service | activity frame flood | low | mitigate | `backend/app/realtime/presence.py:98-104` publishes only when the status differs from the published one. `backend/app/realtime/hub.py:27` bounds the outbound queue at 256 and `hub.py:121` closes a full one with 1013. | closed |
| T-04-04 | Denial of service | dead browsers holding sockets | low | mitigate | `docker-compose.yml:23` runs uvicorn with `--ws-ping-interval 20 --ws-ping-timeout 20`. `backend/app/realtime/presence.py:106-112` publishes offline when the grace ends with no tab left. | closed |
| T-04-05 | Tampering | read frame for a foreign chat | high | mitigate | `backend/app/realtime/ws.py:70` handles a read frame only for a chat topic the socket holds. `backend/app/services/chat.py:22` checks `policy.can_read_chat`. `backend/app/repositories/chat_member.py:59-63` scopes the UPDATE by `ChatMember.chat_id == chat_id` and `ChatMember.user_id == user_id`. Tests: `backend/tests/test_realtime/test_read.py:81` `test_read_for_a_chat_the_sender_is_not_in_is_ignored`, `backend/tests/test_services/test_chat.py:70` `test_a_non_member_read_publishes_nothing`. | closed |
| T-04-06 | Tampering | read seq out of range | medium | mitigate | `backend/app/schemas/events.py:115-117` bounds `ReadTarget.seq` with `Field(ge=1, le=MAX_SEQ)`. `backend/app/repositories/chat_member.py:56` takes `func.least(seq, Chat.last_seq)` and line 62 updates only when `ChatMember.last_read_seq < target`. Test: `backend/tests/test_realtime/test_read.py:61` `test_read_stops_at_the_last_seq_and_an_older_read_does_nothing`. | closed |
| T-04-07 | Denial of service | read frame flood | medium | mitigate | `backend/app/realtime/ws.py:69-77` awaits `mark_read` inside the receive loop, one database session per frame. `backend/app/services/chat.py:27-28` returns before the count, the commit and the publish when the cursor did not move. Test: `backend/tests/test_services/test_chat.py:57` `test_a_read_that_does_not_move_the_cursor_publishes_nothing`. | closed |
| T-04-08 | Information disclosure | read_state.updated | medium | mitigate | `backend/app/services/chat.py:35-42` publishes `ReadStateUpdated` to `user:{user_id}` only. Test: `backend/tests/test_realtime/test_read.py:41` `test_read_moves_the_cursor_and_reaches_every_tab_of_the_reader_only`. | closed |
| T-04-09 | Information disclosure | chat list counts | low | mitigate | `backend/app/api/v1/endpoints/chats.py:18-20` passes the session user's id. `backend/app/repositories/chat_member.py:45` filters `ChatMember.user_id == user_id`, and the lateral count (`chat_member.py:14-26`) is correlated on that same `ChatMember` row. | closed |
| T-04-10 | Information disclosure | presence snapshot | high | mitigate | `backend/app/services/presence.py:11-20` builds the viewer's topics from `policy.readable_chat_ids(db, user_id=user.id)` and lists a user only when `policy.can_see_presence` (`backend/app/policy.py:44`) is true. Test: `backend/tests/test_api/test_presence.py:108` `test_snapshot_never_lists_a_user_who_shares_no_chat`. | closed |
| T-04-11 | Spoofing | GET /api/v1/presence/ without a session | medium | mitigate | `backend/app/api/v1/endpoints/presence.py:16` depends on `current_user`. Test: `backend/tests/test_api/test_presence.py:139` `test_snapshot_without_a_cookie_answers_401`. | closed |
| T-04-12 | Information disclosure | joiner status published to the room | low | accept | Accepted risk AR-04-01. | closed |
| T-04-13 | Tampering | explain_plans.py seed and the cursor UPDATE | medium | mitigate | `scripts/explain_plans.py:197-198` rolls the transaction back in a `finally`. `04-04-SUMMARY.md` records the same messages count (14) and cursor sum (3) before and after the run. | closed |
| T-04-14 | Tampering | ws_smoke.py accounts and rooms | low | accept | Accepted risk AR-04-02. | closed |
| T-04-15 | Tampering | usernames in PresenceMarker | low | mitigate | `frontend/src/components/PresenceMarker.tsx:14` renders `{name}` as a text child. `git grep dangerouslySetInnerHTML -- frontend/src` finds nothing. | closed |
| T-04-16 | Spoofing | own status from activity reports | low | accept | Accepted risk AR-04-03. | closed |
| T-04-17 | Denial of service | activity frames from pointermove | low | mitigate | `frontend/src/ws/activity.ts:4` sets `THROTTLE_MS = 5000`. `activity.ts:25-27` sends at once when the window has passed and otherwise keeps one trailing timer. | closed |
| T-04-18 | Tampering | row actions in a re-sorting list | low | mitigate | `frontend/src/components/RightPanel.tsx:111` keys each row by `member.user_id`. The only action posts to `/api/v1/rooms/{chat_id}/leave` (`RightPanel.tsx:29`), which names the room and no user. | closed |
| T-04-19 | Tampering | client-side counts | low | accept | Accepted risk AR-04-04. | closed |
| T-04-20 | Tampering | read frames from the page | low | mitigate | The server controls are T-04-05 and T-04-06. `frontend/src/pages/ChatPage.tsx:146-147` sends nothing unless the page is visible, the socket is open and the newest seq is past the cursor. | closed |
| T-04-21 | Tampering | room names in sidebar links | low | mitigate | `frontend/src/components/Sidebar.tsx:22` renders `{chat.room.name}` as a text child. `frontend/src/components/AppLayout.tsx:25` sets the title to `(N) Chat` or `Chat`. `git grep dangerouslySetInnerHTML -- frontend/src` finds nothing. | closed |
| T-04-22 | Information disclosure | unread total in the tab title | low | accept | Accepted risk AR-04-05. | closed |
| T-04-SC | Tampering | npm/pip installs (every plan) | low | accept | Accepted risk AR-04-06. `git diff --stat 992876e..HEAD -- backend/pyproject.toml backend/uv.lock frontend/package.json frontend/package-lock.json` prints nothing: no manifest or lock file changed in this phase. | closed |

*Status: open · closed · open — below high threshold (non-blocking)*
*Severity: critical > high > medium > low — only open threats at or above workflow.security_block_on count toward threats_open*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)*

---

## Accepted Risks Log

These six risks were accepted in the plans' threat models when the phase was planned. No person signed them off one by one.

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-04-01 | T-04-12 | Sharing a room is exactly the visibility rule; the joiner chose to join. | Plan 04-03 threat model | 2026-11-28 |
| AR-04-02 | T-04-14 | The smoke registers run-stamped users (wsa/wsb plus a timestamp) on the local demo stack only, as it did in Phase 3. | Plan 04-04 threat model | 2026-11-28 |
| AR-04-03 | T-04-16 | A tab can only report its own interaction age; the server clamps it (T-04-01). | Plan 04-05 threat model | 2026-11-28 |
| AR-04-04 | T-04-19 | Counts are display state; the server's chat list (refetched on every socket open) is the source of truth, and the client never sends a count. | Plan 04-07 threat model | 2026-11-28 |
| AR-04-05 | T-04-22 | The title shows only a number, the same information the sidebar shows to the signed-in user; it resets to "Chat" when the layout unmounts. | Plan 04-09 threat model | 2026-11-28 |
| AR-04-06 | T-04-SC | No plan of this phase installs a package. | Threat models of plans 04-01 to 04-09 | 2026-11-28 |

*Accepted risks do not resurface in future audit runs.*

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-28 | 23 | 23 | 0 | execute-phase orchestrator |

The count is 23 distinct threat IDs across 31 register rows in 9 plans. The audit ran at ASVS level 1: searches plus reading the named code and the names of the tests. No security auditor agent ran, because the workflow skips it at level 1 when the register was written at plan time and the first pass finds no open threat. The audit did not run the tests itself. On the audited commit (`3aba6bc`) the backend suite passed with 382 tests, and the frontend tests, lint and build exited 0.

### Residual notes from the 2026-11-28 audit

None of these changes a status.

1. **T-04-04 guard.** No automated test reads the ping flags in `docker-compose.yml`. The only guard is the acceptance search in `04-01-PLAN.md:165`, which ran once during execution. Removing a flag later would not fail a test.
2. **T-04-05 test wording.** The plan names tests for "a non-member and a subscribed non-member". The socket test covers a chat the sender is not in, and the service test calls `mark_read` directly for a non-member, which is the path a subscribed non-member would reach. No test subscribes a non-member's socket to the topic first.
3. **T-04-07 limit.** A read frame is not rate limited. Each frame that moves the cursor costs one UPDATE, one count and one commit; the declared control is only that frames run one at a time per socket and that a read which moves nothing stops early.

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-11-28
