---
phase: 09-jabber-client-access
verified: 2026-11-29T13:30:00Z
status: human_needed
score: 5/5 roadmap success criteria verified (1 plan-level human check pending)
covered_files:
  - ".planning/phases/09-jabber-client-access/09-01-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-01-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-02-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-02-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-03-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-03-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-04-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-04-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-05-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-05-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-06-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-06-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-07-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-07-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-08-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-08-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-09-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-09-SUMMARY.md"
  - ".planning/phases/09-jabber-client-access/09-10-PLAN.md"
  - ".planning/phases/09-jabber-client-access/09-10-SUMMARY.md"
  - "README.md"
  - "backend/app/api/internal.py"
  - "backend/app/core/config.py"
  - "backend/app/core/lifespan.py"
  - "backend/app/main.py"
  - "backend/app/schemas/xmpp.py"
  - "backend/app/services/auth.py"
  - "backend/app/services/friend_request.py"
  - "backend/app/services/friendship.py"
  - "backend/app/services/room.py"
  - "backend/app/services/room_moderation.py"
  - "backend/app/services/user.py"
  - "backend/app/services/user_ban.py"
  - "backend/app/services/xmpp_client.py"
  - "backend/app/services/xmpp_sync.py"
  - "docker-compose.yml"
  - "xmpp/client/Dockerfile"
  - "xmpp/client/chat_xmpp/client.py"
  - "xmpp/client/chat_xmpp/smoke.py"
  - "xmpp/client/pyproject.toml"
  - "xmpp/client/uv.lock"
  - "xmpp/ejabberd/Dockerfile"
  - "xmpp/ejabberd/compile.sh"
  - "xmpp/ejabberd/ejabberd.yml"
  - "xmpp/ejabberd/entrypoint.sh"
  - "xmpp/ejabberd/extauth.py"
  - "xmpp/ejabberd/mod_local_friends_only.erl"
covered_digest: "v4:sha256:029eb5b95b5e126060bc2164ee56b2d541a3aef9e5defa7aa5230aca724c083c"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Follow the README Jabber section with a real desktop client (Gajim or Profanity): log in as a demo user as <name>@a.chat.test with demo-pass, then try a wrong password, chat with a friend both ways, and join a public room at conference.a.chat.test"
    expected: "Login works after accepting the self-signed certificate once; the wrong password is refused; friend messages arrive in both directions; the room is listed under its web name and can be joined"
    why_human: "Plan 09-10 Task 2 human check; no agent ran a desktop client. The smoke uses slixmpp, not a client a reviewer would use, and does not cover client-specific TLS prompts or the README wording"
  - test: "Confirm the XMPP-03 reading: web and Jabber room histories are separate (a Jabber room shows only its own messages; web messages never appear in it), and the polarity of the other README known-limit lines"
    expected: "The user accepts this meaning of 'public rooms can be joined from a Jabber client as multi-user chats'"
    why_human: "Interpretation of a requirement, recorded as README line and decision D-25; only the user can accept it"
---

# Phase 9: Jabber Client Access Verification Report

**Phase Goal:** Users log in from a standard Jabber client with their web credentials, chat one to one and join public rooms, under the same friend and ban rules as the web app
**Verified:** 2026-11-29T13:30:00Z
**Status:** human_needed
**Re-verification:** No, initial verification

Verified at HEAD (63977df), after review fix 7b5ff8a. SUMMARY claims were not used as evidence; each row cites code or a live probe run by the verifier.

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | User logs in from a Jabber client with web username and password; a wrong password is refused | VERIFIED | `ejabberd.yml` sets `auth_method: external`, `auth_use_cache: false`, c2s `starttls_required: true`. `extauth.py` posts to `/internal/xmpp/auth`; `AuthService.check_xmpp` verifies against the web `password_hash` (DUMMY_HASH for unknown users). Live `docker compose run --rm xmpp-smoke` printed "ok" for wrong password refused, unknown username refused, only PLAIN after STARTTLS, right password signs in, old password refused and new accepted after a web change, and ended with XMPP SMOKE OK. Smoke trusts only the pinned server.crt (`ssl.create_default_context(cafile=...)`). |
| 2 | Two Jabber users on the same server exchange one-to-one messages and see each other's presence | VERIFIED | Live smoke: "friends: a sees b available", "b sees a available", both message directions, chat state, offline message arrives at next login, rosters show subscription both. Roster pair written after the accept commit (`friend_request.py:127-128`) and restored by the reconcile. |
| 3 | A Jabber client joins a public room as a multi-user chat | VERIFIED (client-level human check pending) | Live smoke: "muc: disco lists the room under its web name", a and b join, see real JIDs, joining adds no web member, unknown address refused, rename reflected, invitation refused, ban makes the user an outcast and rejoin is refused. `room.py` creates, renames, destroys the MUC after commit; `xmpp_sync.reconcile_rooms` rebuilds them. A desktop client join is in the human items. |
| 4 | A personal message from a Jabber client to a non-friend, or to a user who banned the sender, is not delivered | VERIFIED | `mod_local_friends_only.erl` (compiled into the image, hooks at priority 30) refuses unless `mod_roster:is_subscribed`; `mod_block_strangers` and `roster_edit: deny all` back it. Live smoke: stranger message, typing, directed presence, subscribe, IQ, invitation, headline, forged errors and offline message all not delivered; roster set answered not-allowed; after a web ban neither direction delivers message, typing, presence or subscribe, forged errors are dropped, and both rosters drop the pair. Ban/unfriend delete roster items after commit (`user_ban.py:59-60`, `friendship.py:47-48`). |
| 5 | The Jabber server is an ejabberd container in the compose stack, and the Python XMPP code uses slixmpp | VERIFIED | `xmpp/ejabberd/Dockerfile` `FROM ghcr.io/processone/ejabberd:26.09.1`; compose service `ejabberd` has no profile; `docker compose ps` shows it healthy, `ejabberdctl status` reports 26.9.0 running. `xmpp/client/pyproject.toml` pins `slixmpp==1.17.0` and the lock file resolves it; smoke and `client.py` use slixmpp. |

Plan-level truths checked against code: shared-secret route returns 403 without or with a wrong header (live probe from inside the backend), mounted with `include_in_schema=False`, and absent from the web origin (nginx proxies only `/api/`, `/ws`, `/mailpit/`; POST to `/internal/xmpp/auth` on :8080 gives 405). Empty `XMPP_AUTH_SECRET` from compose falls back to the default, so the secret check is not open. Admin API: `register` refused with 403, `status` allowed with 200. Only 5222 is published (5269 and 5281 not). Backend and web do not depend on ejabberd.

**Score:** 5/5 roadmap truths verified; 0 behavior-unverified. One plan-level truth (09-10, tagged backstop) needs a human.

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| `backend/app/api/internal.py`, `schemas/xmpp.py` | VERIFIED | compare_digest secret dependency; ops auth, isuser, removeuser only (setpass and tryregister fail validation) |
| `backend/app/services/auth.py` check_xmpp | VERIFIED | lowercased username, per-username Jabber limiter, refund on pool 503 |
| `backend/app/services/xmpp_client.py`, `xmpp_sync.py` | VERIFIED | HEAD reads ejabberd state before the DB and deletes before adding (fix 7b5ff8a) |
| `xmpp/ejabberd/{Dockerfile,ejabberd.yml,extauth.py,entrypoint.sh,compile.sh,mod_local_friends_only.erl}` | VERIFIED | module compiled at build; hooks for receive, send, offline, subscription |
| `xmpp/client/*` | VERIFIED | slixmpp pinned and locked; smoke under profile tools |
| `docker-compose.yml`, `README.md` | VERIFIED | ejabberd service, ejabberd-data volume, a.chat.test alias, XMPP_PORT; README Ports row, Jabber section, known limits |

### Key Link Verification

| From | To | Status | Details |
|------|----|--------|---------|
| `main.py` | `internal.py` | WIRED | `include_router(internal_router, prefix="/internal/xmpp", include_in_schema=False)` |
| `extauth.py` | backend route | WIRED | live login works through it |
| `friend_request.py`, `friendship.py`, `user_ban.py`, `user.py`, `auth.py`, `room.py`, `room_moderation.py` | `xmpp_client` | WIRED | all calls inside `run_after_commit` (grep, lines listed under criterion 2 and 4) |
| `lifespan.py` | `xmpp_sync.run` | WIRED | named task `xmpp-reconcile` (line 27) |
| `Dockerfile` | `compile.sh` | WIRED | module built into the image; smoke proves the filter acts |

### Data-Flow Trace (Level 4)

| Artifact | Data | Source | Real data | Status |
|----------|------|--------|-----------|--------|
| Jabber login | password check | web `users.password_hash` via check_xmpp | yes | FLOWING |
| Rosters | friend pairs | `policy.messaging_username_pairs` (friendships minus bans) | yes | FLOWING |
| MUC list | room name, description, outcasts | public rooms and room bans | yes | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| End-to-end Jabber behavior | `docker compose run --rm xmpp-smoke` | all ok, XMPP SMOKE OK | PASS |
| Phase backend tests | `pytest test_xmpp_sync test_xmpp_auth test_xmpp_client test_xmpp_sessions` | 59 passed | PASS |
| Secret guard | POST `/internal/xmpp/auth` without and with wrong header from the backend container | 403, 403 | PASS |
| Admin API allow-list | `register` / `status` via http://ejabberd:5281/api | 403 / 200 | PASS |

Full backend (992) and frontend (538) suites were run by the orchestrator on HEAD; not repeated.

### Probe Execution

No `probe-*.sh` declared or present for this phase. The smoke above is the phase's runnable check. SKIPPED.

### Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| XMPP-01 | 09-01, 02, 03, 08, 10 | Log in from a Jabber client with web credentials | SATISFIED | criterion 1 |
| XMPP-02 | 09-05, 10 | One-to-one messages and presence on one server | SATISFIED | criterion 2 |
| XMPP-03 | 09-07, 09, 10 | Public rooms joinable as MUC | SATISFIED (reading of separate histories awaits user confirmation) | criterion 3 |
| XMPP-04 | 09-04, 05, 06, 09, 10 | Friends-only and ban rules for personal messages | SATISFIED | criterion 4 |
| XMPP-10 | 09-02, 03, 04, 10 | ejabberd container; slixmpp for Python XMPP code | SATISFIED | criterion 5 |

All five IDs appear in plan frontmatter and in REQUIREMENTS.md (marked Complete). No orphaned IDs: XMPP-05 to XMPP-09 and XMPP-11 map to Phase 10.

### Anti-Patterns Found

None blocking. Scan of phase source files for TBD, FIXME, XXX, TODO, HACK found nothing.

Advisory (from 09-REVIEW-DISPOSITION.md, skipped or open, none contradicts a success criterion):

| Finding | Note |
|---------|------|
| WR-03 skipped | Five wrong passwords block a username's Jabber login for 5 minutes (designed, D-04, documented in README); a third party can trigger it for a victim |
| WR-04 skipped | extauth `isuser` answers false when the backend is unreachable |
| WR-02 skipped | One failing ejabberd call aborts that reconcile pass; it retries after the retry delay |
| IN-02 open | `XMPP_LOCAL_FRIENDS_ONLY=false` is an opt-in switch that turns the filter off; default is true |
| IN-06 open | Smoke leaves its throwaway accounts and a room in the stack |

### Prohibitions

All plan prohibitions are judgment-tier and were reviewed, not hard-gated. Checked: extauth route writes nothing (check_xmpp only reads and mutates the in-memory limiter); no register command on the admin API (live 403); smoke never disables certificate checks (pinned cafile); the stranger filter asks only the roster inside ejabberd (no backend call in the .erl); no Jabber path lets a banned user reach the banner (live smoke); sync calls run after commit and never fail the request; README tells no one to disable TLS checks. Flagged for human awareness: these are LLM-judged, non-authoritative.

### Human Verification Required

#### 1. Real desktop Jabber client run

**Test:** Follow the README with Gajim or Profanity: log in as a demo user (<name>@a.chat.test, demo-pass), try a wrong password, chat with a friend both ways, join a public room.
**Expected:** Login works after accepting the self-signed certificate; wrong password refused; friend chat both ways; public room listed under its web name and joinable.
**Why human:** Plan 09-10 Task 2 human check, not run by any agent.

#### 2. XMPP-03 reading

**Test:** Confirm that separate web and Jabber room histories satisfy XMPP-03, and read the other README known-limit lines.
**Expected:** User accepts the reading.
**Why human:** Requirement interpretation.

### Gaps Summary

No gaps. All five roadmap success criteria hold at HEAD, backed by the live smoke, the live probes above and code reading. Status is human_needed only because the real-client check and the XMPP-03 confirmation from plan 09-10 have not been done by a person.

---

_Verified: 2026-11-29T13:30:00Z_
_Verifier: Claude (gsd-verifier)_
