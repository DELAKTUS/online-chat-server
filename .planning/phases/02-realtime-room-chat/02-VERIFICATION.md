---
phase: 02-realtime-room-chat
verified: 2026-11-28T00:00:00Z
status: human_needed
score: 5/5 must-haves verified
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
covered_digest: "v4:sha256:28b00412c25d435ac85a7d8718ab2a09449580f581cc719c06101a379764aacc"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Open the app in two real browsers (also via http://127.0.0.1:8080) in the same public room; A sends a multiline message with emoji"
    expected: "Appears in B within 3 s, in order, line breaks and emoji intact"
    why_human: "Real browser sockets, focus and rendering are not exercised by jsdom"
  - test: "With B open run docker compose stop backend, wait ~10 s, docker compose start backend"
    expected: "B shows Reconnecting..., then every missed message exactly once; a send during the outage ends Not sent and Retry works after reconnect"
    why_human: "Needs a real server outage in a real browser"
  - test: "Close every B tab; A sends 3 messages; B opens the app"
    expected: "B sees all 3 once"
    why_human: "Needs closed tabs and a later visit"
  - test: "Enter a room, then Leave via the dialog; open another tab of the same user"
    expected: "Only the entered room's accordion group stays open; dialog has Cancel focused; room drops from every tab; the open tab shows You left #name"
    why_human: "Visual compaction and focus behaviour"
  - test: "From A's Sessions screen log out B's session"
    expected: "B's tabs load /login?session=ended with the session-ended notice within a second; the tab that signs itself out does not show it"
    why_human: "Two browsers and the login notice"
  - test: "Look at the main chat screen"
    expected: "Dense, flat classic web chat: top menu, left list, centre messages, bottom input, right members panel; no avatars, bubbles, cards or shadows"
    why_human: "Visual judgment (UI-02, UI-08)"
---

# Phase 2: Realtime Room Chat Verification Report

**Phase Goal:** Signed-in users create and join public rooms and talk in real time in the classic chat layout; messages persist and reach every member after offline periods, reconnects and restarts
**Verified:** 2026-11-28
**Status:** human_needed
**Re-verification:** No, initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Classic layout: top menu (Public Rooms, Private Rooms, Contacts, Sessions, Profile, Sign out), left list that compacts accordion-style, messages centre, input bottom, members right | VERIFIED (visual judgment pending) | AppLayout.tsx has the header with all six items, Sidebar (Radix Accordion; setOpen([activeGroup]) on room entry; ROOMS and CONTACTS sections), Outlet, RightPanel shown on /chats/:id; ChatPage has Composer at the bottom. Frontend tests pass (135). Look is a human item |
| 2 | Create room (unique name, description, visibility, becomes owner); catalog with name, description, member count; search; join; leave; owner cannot leave | VERIFIED | Live against :8080: create 201, owner role in members, case-insensitive duplicate name 409, catalog search returns name/description/member_count, join 201 and repeat 409, owner leave 403, member leave 204 and later read 403. Banned/private join refusal in policy.join_refusal |
| 3 | Multiline UTF-8 with emoji up to 3 KB reaches other online members within 3 s in order; longer refused | VERIFIED | Live: 3072-byte message 201, 3074-byte 422 (also DB CHECK ck_messages_text_size and composer byte counter); emoji and newline accepted; live socket smoke through nginx: delivery 0.010 s, same text and client_msg_id; seq allocated by row-locking UPDATE chats.last_seq, test_concurrent_sends_get_gapless_seqs passes |
| 4 | Offline member sees missed messages; reconnect shows every missed message exactly once; messages survive stack stop/start | VERIFIED (real-outage run pending) | Live: after_seq=2 returns seqs 3,4,5 only; duplicate client_msg_id 409; client merges by seq (Map), resyncMessages on socket open, removes unobserved caches, resets failed catch-ups; socket.test and ChatPage.test cover these. Messages are committed rows in Postgres on named volume chat_db-data; oldest message (22:36:37) predates the db container's last start (22:36:51) |
| 5 | Logging out a session from Sessions cuts that browser's access at once and closes its open chat connection | VERIFIED | DELETE /sessions/{id} then hub.close_session(id, 4401) after commit; live smoke: A2's socket closed with 4401; also expiry timer (test_socket_is_closed_with_4401_when_its_session_expires) and client endSession on 4401; foreign Origin refused 403 |

**Score:** 5/5 truths verified (0 present, behavior-unverified)

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| backend/app/realtime/hub.py, ws.py | VERIFIED | Real queue-per-connection hub, Origin and cookie check before accept, 1013 on slow consumer, 4401 close |
| backend/app/services/{message,room,session,chat}.py | VERIFIED | Commit then run_after_commit publish; policy checks via app/policy.py |
| backend/migrations/versions/0004, 0005 | VERIFIED | chats, chat_members, messages with seq, size CHECK, unique constraints; test_migrations_match_models passes |
| frontend Sidebar, RightPanel, ChatPage, MessageList, Composer, PublicRoomsPage, socket.ts, events.ts | VERIFIED | Substantive, wired from App routes and AppLayout; data flows from REST and /ws |

### Key Link Verification

| From | To | Via | Status |
|------|----|-----|--------|
| messages endpoint | hub | message_service.send then hub.publish after commit | WIRED |
| /ws | policy.readable_chat_ids | subscribe to member chats on connect | WIRED |
| join/leave/create | hub | subscribe_user / revoke_membership after commit | WIRED |
| AppLayout | socket.ts | startSocket on me id; stopSocket on sign-out | WIRED |
| socket onopen | resyncMessages | per observed chat | WIRED |
| session logout | hub.close_session 4401 | after commit | WIRED |
| nginx /ws | backend | Upgrade headers, 3600 s read timeout; uvicorn ping 20 s | WIRED |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Backend suite | uv run pytest -q | 254 passed | PASS |
| Frontend suite | vitest run; tsc --noEmit; biome check | 135 passed, no type errors, clean | PASS |
| Socket smoke through nginx (copy of scripts/ws_smoke.py pointed at localhost:8080) | python live_smoke.py | WS SMOKE OK (latency 0.010 s, 4401, Origin refused) | PASS |
| Room, membership, message, history REST flow | live_api.py against :8080 | all expected statuses as listed above | PASS |

### Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| ROOM-01 | SATISFIED | create room, owner, unique name 409 |
| ROOM-02 | SATISFIED | catalog with name, description, member_count |
| ROOM-03 | SATISFIED | q search (live) and debounced UI |
| ROOM-04 | SATISFIED | join; banned and private refused in policy.join_refusal |
| ROOM-07 | SATISFIED | leave 204, owner 403 |
| MSG-01 | SATISFIED | 3 KB multiline emoji, 422 above |
| MSG-06 | SATISFIED | persisted, ordered by seq |
| MSG-08 | SATISFIED | history/after_seq on open; unobserved caches dropped |
| MSG-09 | SATISFIED | 0.010 s delivery over live socket |
| MSG-10 | SATISFIED | after_seq resync, seq dedupe, client_msg_id idempotency; real outage run is a human item |
| PERF-04 | SATISFIED | Postgres named volume; rows predate last container start |
| UI-02 | SATISFIED | layout in AppLayout, Sidebar, RightPanel, Composer |
| UI-03 | SATISFIED | accordion compacts to the active group |
| UI-08 | NEEDS HUMAN | visual judgment |
| SESS-02 | SATISFIED | live 4401 close on session logout |

All 15 IDs appear in plan frontmatter and are marked Complete in REQUIREMENTS.md; no orphaned requirements for Phase 2.

### Anti-Patterns Found

No TBD, FIXME, XXX, TODO or HACK markers in phase files. No stubs. Review disposition: CR-01 and WR-01 to WR-04 fixed (commits 6a9b370 to 9476095), six info findings open (IN-01 to IN-06), none blocking. IN-03: account deletion will be blocked by room ownership, to be handled in Phase 8.

### Human Verification Required

See frontmatter list: two-browser live delivery, real server outage reconnect, offline catch-up with closed tabs, accordion and leave flow, cross-browser session logout notice, classic look.

### Gaps Summary

No gaps. Automated and live evidence support every roadmap criterion. Not run: scripts/explain_plans.py (K029 plan check, claimed clean in 02-09 summary), and a stack restart (persistence shown from row timestamps against container start instead).

---

_Verified: 2026-11-28_
_Verifier: Claude (gsd-verifier)_
