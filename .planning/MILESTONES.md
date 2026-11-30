# Milestones

## v1.0 MVP (Shipped: 2026-11-30)

**Delivered:** A classic web chat that starts with `docker compose up` and covers every core requirement of the jam document (sections 1–5), plus Jabber access, two federated XMPP servers, a load test, admin screens and a personal-message bridge (section 6).

**Phases completed:** 10 phases (1–10), 129 plans, 264 tasks
**Closeout type:** override_closeout
**Timeline:** 4 days (2026-11-27 → 2026-11-30), 776 commits
**Code:** about 22,650 lines of Python and 17,354 lines of TypeScript
**Git range:** b4ec53d → v1.0

**Key accomplishments:**
- Accounts: registration, sign-in with revocable server-side sessions, a Sessions screen, and password reset through the Mailpit catcher, all running from `docker compose up` behind one nginx origin
- Realtime rooms: WebSocket hub with bounded per-socket queues, public room catalog, persistent keyset history with infinite scroll, and replies, edits, deletes and typing indicators
- Presence across tabs (online, AFK, offline) with under 2 s propagation, and unread counts in the sidebar and the tab title
- Attachments by button, paste and drag-and-drop with 20 MB and 3 MB limits, served only to current members through a policy-checked route
- Private rooms, the Manage room dialog, bans and admin roles, friends, user-to-user bans, personal dialogs, account deletion, demo seed and a 300-user capacity check
- Jabber: ejabberd logins against the web accounts, friends-only rosters, public rooms as MUC, two federated servers, a 50+50 client load test, site-admin dashboards and a web-to-Jabber personal-message bridge

**Archives:** [v1.0-ROADMAP.md](milestones/v1.0-ROADMAP.md), [v1.0-REQUIREMENTS.md](milestones/v1.0-REQUIREMENTS.md), [v1.0-MILESTONE-AUDIT.md](milestones/v1.0-MILESTONE-AUDIT.md), phase directories in `milestones/v1.0-phases/`

### Verification overrides

- Known verification overrides: 2 newly acknowledged, 0 carried forward from a prior close (see STATE.md Deferred Items)
- Phases 1–9: VERIFICATION.md was stale at close because later phases changed files those checks cover. Each phase had passed verification and UAT, and the milestone audit passed all 101 requirements, 55 integration seams and 32 flows. The user accepted the close on 2026-11-30 without a re-run.
- Phase 10: the bridge shipped past its time box; the user accepted this at Phase 10 UAT on 2026-11-30.

### Known tech debt

Audit status `tech_debt`, with no blockers. The full list is in [v1.0-MILESTONE-AUDIT.md](milestones/v1.0-MILESTONE-AUDIT.md). The main items:
- Race and failure paths: a send racing a ban or removal, an invite re-read after commit, and the bridge has no retry while the gateway is down
- 300 sockets reconnecting at the same moment in a 1000-member room overflow the 256-frame queue and close with 1013
- The history row shift remains on about 1 in 80 wheel-scrolled pages under load (backlog 999.1)
- Phase 6 review findings were never triaged; several review findings in other phases were skipped or deferred

---
