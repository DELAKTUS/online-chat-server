# Roadmap: Online Chat Server

## Milestones

- ✅ **v1.0 MVP** — Phases 1-10 (shipped 2026-11-30) — [archive](milestones/v1.0-ROADMAP.md)

## Phases

<details>
<summary>✅ v1.0 MVP (Phases 1-10) — SHIPPED 2026-11-30</summary>

- [x] Phase 1: Runnable Stack and Accounts (15/15 plans) — completed 2026-11-29
- [x] Phase 2: Realtime Room Chat (18/18 plans) — completed 2026-11-29
- [x] Phase 3: Message Actions and History (12/12 plans) — completed 2026-11-29
- [x] Phase 4: Presence and Unread Indicators (9/9 plans) — completed 2026-11-29
- [x] Phase 5: Attachments (14/14 plans) — completed 2026-11-29
- [x] Phase 6: Private Rooms and Moderation (13/13 plans) — completed 2026-11-29
- [x] Phase 7: Friends, User Bans and Personal Dialogs (15/15 plans) — completed 2026-11-29
- [x] Phase 8: Account Deletion and Release Readiness (12/12 plans) — completed 2026-11-29
- [x] Phase 9: Jabber Client Access (10/10 plans) — completed 2026-11-29
- [x] Phase 10: Federation, Load Test, Admin Screens and Bridge (11/11 plans) — completed 2026-11-30

</details>

## Backlog

### Phase 999.1: Follow-up — Phase 03 deferred UAT follow-up: Test 2 (BACKLOG)

**Goal:** Resolve the UAT checkpoint deferred during Phase 03 verification
**Source phase:** 03
**Deferred at:** 2026-11-29 during /gsd-execute-phase 3 --gaps-only
**Follow-ups:**
- [ ] Test 2: older history pages land with no row shift in every case. After plan 03-12, under host load 9 to 12 a row still stays shifted 42 px on about 1 in 80 wheel-scrolled pages (5 of 429; 0 of 60 script-scrolled), because react-virtuoso drops its correction when it arrives more than 50 ms after the last scroll. Remove the dependence on that window, for example with an anchor restore after the page lands, and prove it with scripts/history_prepend_frames.mjs under load (deferred 2026-11-29)
