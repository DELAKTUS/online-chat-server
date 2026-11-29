---
phase: 02-realtime-room-chat
verified: 2026-11-29T13:10:00Z
status: passed
score: 6/6 must-haves verified
covered_files:
  - .planning/phases/02-realtime-room-chat/02-01-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-01-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-02-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-02-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-03-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-03-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-04-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-04-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-05-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-05-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-06-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-06-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-07-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-07-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-08-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-08-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-09-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-09-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-10-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-10-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-11-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-11-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-12-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-12-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-13-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-13-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-14-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-14-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-15-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-15-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-16-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-16-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-17-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-17-SUMMARY.md
  - .planning/phases/02-realtime-room-chat/02-18-PLAN.md
  - .planning/phases/02-realtime-room-chat/02-18-SUMMARY.md
  - backend/app/api/v1/endpoints/chats.py
  - backend/app/api/v1/endpoints/messages.py
  - backend/app/api/v1/endpoints/rooms.py
  - backend/app/policy.py
  - backend/app/realtime/hub.py
  - backend/app/realtime/ws.py
  - backend/app/services/message.py
  - backend/app/services/room.py
  - backend/app/services/session.py
  - backend/migrations/versions/0004_create_chats.py
  - backend/migrations/versions/0005_create_rooms.py
  - frontend/src/chats/messages.ts
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/Composer.tsx
  - frontend/src/components/RightPanel.tsx
  - frontend/src/components/Sidebar.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/pages/PublicRoomsPage.tsx
  - frontend/src/ws/events.ts
  - frontend/src/ws/socket.ts
covered_digest: "v4:sha256:603fc7876a9024f8d5f54cd791e39a6142178e9c0bd32dd83bdca52ccfd0da0f"
behavior_unverified: 0
overrides_applied: 1
overrides:
  - must_have: "Leave room confirmation lands on /public-rooms with the notice You left #name"
    reason: "The leaving tab shows the generic notice You no longer have access to this room in about half the runs (race between RightPanel.tsx:35 navigate and the ChatPage.tsx:197 lostAccess redirect); the other tab always shows You left #name; the room is removed and access is revoked in every run"
    accepted_by: "user (02-UAT.md, 2026-11-29)"
    accepted_at: "2026-11-29T13:01:50Z"
re_verification:
  previous_status: human_needed
  previous_score: 5/5
  gaps_closed:
    - "Six human-verification items (02-VERIFICATION.md frontmatter) all resolved: 02-UAT.md 6 of 6 passed in real Chrome on a fresh compose stack"
  gaps_remaining: []
  regressions: []
---

# Phase 2: Realtime Room Chat Verification Report

**Phase Goal:** Signed-in users create and join public rooms and talk in real time in the classic chat layout; messages persist and reach every member after offline periods, reconnects and restarts
**Verified:** 2026-11-29
**Status:** passed
**Re-verification:** Yes. The earlier report (human_needed) went stale because later phases edited 16 covered files. Every must-have was re-checked against the current tree. Controls replaced by stricter successors count as present: `policy.post_refusal` for `can_post`, `fk_rooms_owner_admin` (migration 0008) for `fk_rooms_owner_member`.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Classic layout: top menu (Public Rooms, Private Rooms, Contacts, Sessions, Profile, Sign out), room and contact list on the left that compacts accordion-style, messages in the centre, input at the bottom, members panel on the right | VERIFIED | AppLayout.tsx:70-99 has all six menu items, renders Sidebar, Outlet and RightPanel (shown on /chats/:id). Sidebar.tsx uses Radix Accordion with groups Public/Private Rooms plus a CONTACTS section (line 153); lines 95-102 expand both groups with no room open and `setOpen([activeGroup])` on entering a room. Composer.tsx sits at the bottom of ChatPage. Look judged in UAT test 6 (pass). Only avatar/bubble/shadow hit in frontend/src is a floating scroll-to-latest pill in MessageList.tsx:198, not an avatar or message bubble |
| 2 | Create room (unique case-insensitive name, description, visibility, creator becomes owner); public catalog shows name, description, member count; search; join; leave; owner cannot leave | VERIFIED | Live on :8082 (live_api.py): create 201 with owner_id, duplicate name 409, catalog `q` search returns name/description/member_count, join 201, repeat join 409, owner leave 403 "The owner cannot leave the room", member leave 204, read and post after leave 403. Code: room.py create_room maps `uq_rooms_name` to 409, join_room locks the room and runs `policy.join_refusal`, leave_room runs `policy.can_leave` then `hub.revoke_membership` after commit |
| 3 | Multiline UTF-8 text with emoji up to 3 KB reaches other online members within 3 s, in order; longer text refused | VERIFIED | Live: 3072-byte text 201, 3074-byte 422, emoji plus newline 201. Composer.tsx:15-74 counts UTF-8 bytes (TextEncoder), counter past 90 percent, Send disabled above 3072. Delivery: live ws_smoke through nginx on :8082 passed with 0.018 to 0.034 s latency for ban, delete, friend and dialog events; MessageService.send publishes `MessageCreated` only after `db.commit()` through `run_after_commit`. seq is allocated by `chat_repository.next_seq`; `test_concurrent_sends_get_gapless_seqs` passes; UAT test 1 pass in two real browsers |
| 4 | Offline member sees missed messages on next open; after reconnect every missed message appears exactly once; messages survive stack stop/start | VERIFIED | Live: `after_seq=2` returns seqs [3,4,5] with has_more false; duplicate `client_msg_id` 409. Client: messages.ts `mergeMessages` keys by seq in a Map, `resyncMessages` fetches `after_seq`; socket.ts `onopen` calls `resyncOpenChats`. Persistence: compose `db-data:/var/lib/postgresql` named volume, rows are committed Postgres rows. UAT 2 (real backend outage and restart) and UAT 3 (all tabs closed, 3 messages, reopen) pass. Targeted vitest on src/ws, ChatPage, chats passes |
| 5 | Logging out a session from Sessions cuts that browser's access at once and closes its open chat connection | VERIFIED | session.py:31 `hub.close_session(session_id, 4401)` after commit; `end_session` scopes the delete by caller via `get_for_user`; also `hub.close_user` in auth.py:241 and user.py:89. ws.py checks Origin against Host, resolves the cookie, re-resolves the session under the user lock, and schedules a 4401 close at session expiry (`test_socket_is_closed_with_4401_when_its_session_expires` passes). socket.ts:73 ends the client session on 4401. UAT 5 pass: other browser lands on /login?session=ended |
| 6 | (plan truth) Leaving through the confirm dialog lands on /public-rooms with "You left #name" | PASSED (override) | RightPanel.tsx:35 navigates with the "You left #name" notice and the other tab always shows it; in the leaving tab ChatPage.tsx:197 sometimes wins the race and shows "You no longer have access to this room". Room removal and revocation hold in every run. Accepted by the user in UAT, see overrides |

**Score:** 6/6 truths verified (5 roadmap criteria, 1 plan-level truth carried by override), 0 present and behavior-unverified

### Behavior-dependent truths

Truths 3, 4 and 5 assert ordering, cancellation and reconnect invariants. Each has a passing named test (`test_concurrent_sends_get_gapless_seqs`, `test_socket_is_closed_with_4401_when_its_session_expires`, `test_after_seq_pages_forward_in_ascending_order`, vitest socket and ChatPage suites) and a real-browser UAT pass, so none is left PRESENT_BEHAVIOR_UNVERIFIED.

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| backend/app/realtime/hub.py (162 lines), ws.py | VERIFIED | Bounded 256-frame queue per connection, 1013 on full queue, per-user lock, `close_session`/`close_user`, `revoke_membership`; /ws wired in main.py via `app.include_router(ws_router)` |
| backend/app/services/{message,room,session}.py | VERIFIED | Commit, then `run_after_commit` publish; policy checks through app/policy.py |
| backend/app/api/v1/endpoints/{rooms,messages,chats}.py | VERIFIED | Routes registered in api.py; statuses confirmed live |
| backend/migrations/versions/0004, 0005 (and 0008) | VERIFIED | chats, chat_members, messages, rooms; stack migrated cleanly on a fresh compose (UAT) |
| frontend AppLayout, Sidebar, RightPanel, ChatPage, Composer, PublicRoomsPage, ws/socket.ts, ws/events.ts, chats/messages.ts | VERIFIED | Substantive, imported and used; data comes from REST and /ws, no static fallbacks |
| frontend/nginx.conf /ws | VERIFIED | Upgrade headers, `Host $http_host`, `proxy_read_timeout 3600s`, `client_max_body_size 21m` |

### Key Link Verification

| From | To | Via | Status |
|------|----|-----|--------|
| messages endpoint | hub | MessageService.send then hub.publish after commit | WIRED |
| /ws | policy.readable_chat_ids | subscribe to member chats on connect | WIRED |
| join/leave/create | hub | subscribe_user and revoke_membership after commit | WIRED |
| AppLayout | socket.ts | startSocket on me id (line 28), stopSocket on sign-out (line 49) | WIRED |
| socket onopen | resyncMessages | resyncOpenChats per observed chat | WIRED |
| session logout | hub.close_session 4401 | after commit | WIRED |
| nginx /ws | backend | Upgrade headers, 3600 s read timeout | WIRED |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| ChatPage / MessageList | messages | GET /chats/{id}/messages (message_repository) and message.created events | Yes, live responses above | FLOWING |
| Sidebar | chats | GET /chats/ plus membership events | Yes | FLOWING |
| PublicRoomsPage | catalog | GET /rooms/?q= with grouped member_count | Yes, live catalog row | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Room, membership, message, history REST flow | custom script against http://localhost:8082 | all statuses as in the truths table | PASS |
| Socket flow through nginx | copy of scripts/ws_smoke.py pointed at localhost:8082 | WS SMOKE OK | PASS |
| Backend targeted suites (test_ws, test_hub, rooms, room_membership, messages, sessions, test_services) | uv run pytest | 350 passed | PASS |
| Frontend targeted suites (ws, ChatPage, chats, Sidebar, AppLayout, Composer, RightPanel, PublicRoomsPage) | npx vitest run | 12 files, 343 passed | PASS |
| Full suites (reported by orchestrator, not re-run) | pytest, vitest | 989 backend collected (confirmed with --collect-only), 538 frontend reported passed | NOT RE-RUN |

### Probe Execution

No phase-declared probe scripts. Probe execution skipped.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| ROOM-01 | 02-05, 02-11, 02-12 | Create room, unique name, owner | SATISFIED | create 201, duplicate 409 |
| ROOM-02 | 02-05, 02-12 | Public catalog with name, description, member count | SATISFIED | live catalog row |
| ROOM-03 | 02-05, 02-12 | Search catalog by text | SATISFIED | `q` search live; 300 ms debounce in PublicRoomsPage |
| ROOM-04 | 02-06, 02-12 | Join public room unless banned | SATISFIED | join 201, repeat 409; `policy.join_refusal` |
| ROOM-07 | 02-06, 02-13 | Leave room; owner cannot | SATISFIED | 204, owner 403 |
| MSG-01 | 02-07, 02-15 | 3 KB multiline emoji text | SATISFIED | 3072 ok, 3074 422 |
| MSG-06 | 02-07, 02-15 | Persistent, chronological | SATISFIED | seq-ordered rows; live history |
| MSG-08 | 02-07, 02-16 | Offline messages shown on next open | SATISFIED | after_seq resync; UAT 3 |
| MSG-09 | 02-02, 02-03, 02-15 | Delivery to online recipients within 3 s | SATISFIED | 0.018 to 0.034 s live; UAT 1 |
| MSG-10 | 02-03, 02-15, 02-16 | After reconnect every missed message exactly once | SATISFIED | seq Map dedupe, client_msg_id 409; UAT 2 |
| PERF-04 | 02-01, 02-09 | Messages survive restarts | SATISFIED | Postgres named volume; UAT 2 restart |
| UI-02 | 02-04, 02-10 and others | Top menu, left list, centre, bottom input, right panel | SATISFIED | AppLayout.tsx:70-107 |
| UI-03 | 02-10, 02-13 | List compacts accordion-style on room entry | SATISFIED | Sidebar.tsx:95-102; UAT 4 |
| UI-08 | 02-04, 02-10 | Classic web chat look | SATISFIED | UAT 6 pass (visual judgment) |
| SESS-02 | 02-03, 02-06, 02-17 | Logged-out session loses access, sockets closed | SATISFIED | 4401 close; UAT 5 |

All 15 IDs appear in plan frontmatter, are marked Complete in REQUIREMENTS.md, and no further requirement maps to Phase 2 without a claiming plan (no orphans).

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| (backend/app, frontend/src) | - | TBD, FIXME, XXX, TODO, HACK | none found | grep returned no match |
| frontend/src/components/MessageList.tsx | 198 | rounded-full pill with shadow (scroll-to-latest button) | Info | Not an avatar or bubble; UI-08 passed UAT |

Review disposition (02-REVIEW-DISPOSITION.md): CR-01 and WR-01 to WR-04 fixed; six info findings (IN-01 to IN-06) open, none blocking. 02-SECURITY.md: 44 of 44 threats closed, 0 open.

### Accepted residuals (observed in UAT, accepted by the user)

1. A send during a roughly 10 s backend outage stays "sending" and is delivered after restart, instead of showing "Not sent", because nginx holds the stale upstream IP ("Not sent" appears after about 40 to 60 s). No message is lost or duplicated; plan truth 02-15 (a pending row is marked "sending" or "Not sent", never confirmed early) holds. The earlier UAT wording "ends Not sent" is stricter than the plan truth.
2. Leave notice race, see truth 6 and overrides.

### Human Verification Required

None. The six items from the earlier report were completed in 02-UAT.md (6 passed, 0 issues).

### Gaps Summary

No gaps. Every roadmap criterion holds in the current tree, with live evidence on a fresh stack, passing named tests, and real-Chrome UAT. Not done in this pass: a full suite re-run (relied on the orchestrator's reported 989 backend and 538 frontend passes; 350 backend and 343 frontend tests in the phase's area were re-run and pass) and scripts/explain_plans.py.

---

_Verified: 2026-11-29_
_Verifier: Claude (gsd-verifier)_
