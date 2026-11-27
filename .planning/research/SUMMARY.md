# Project Research Summary

**Project:** Chat (classic web chat server with Jabber/XMPP access and federation)
**Domain:** Classic web chat (rooms, DMs, friends, presence, attachments, moderation) on FastAPI + WebSocket + PostgreSQL + React/TS SPA, shipped by `docker compose up`, plus XMPP client access and server-to-server federation
**Researched:** 2026-11-27
**Confidence:** MEDIUM overall (HIGH for the web core, MEDIUM to LOW for XMPP)

## Executive Summary

This is a classic, single-process web chat: one FastAPI/uvicorn worker, one PostgreSQL, one nginx, one mail catcher, all started by `docker compose up`. Rooms and personal dialogs share one message pipeline (a `chats` table with `kind` = room | dm). Sessions are server-side rows behind an opaque HttpOnly cookie, because the Sessions screen needs per-session listing and revocation. Experts build this shape with an in-process connection hub, per-socket bounded queues, a per-chat `seq` cursor, keyset pagination, and one central permission module used by REST, WebSocket, file download and any XMPP path. At 300 users this needs no Redis, broker or multi-worker setup.

The Jabber part should not be built as an XMPP server in Python. No production-grade Python XMPP server exists. The recommended route is ejabberd 26.09.1 as a separate container (c2s, s2s, MUC, MAM) that authenticates users against the FastAPI backend through an external-auth script, with slixmpp used for load-test clients and any optional bridge. Build Jabber last, behind a compose profile, so it cannot break the core `docker compose up`.

The main risks are: (1) reviewers cannot get a working stack from a clean clone (healthchecks, migrations on start, no required `.env`, nginx WebSocket and body-size settings); (2) authorization enforced on REST but not on WebSocket subscriptions, file downloads or history, so banned users keep receiving live messages; (3) presence modelled per user instead of per tab; (4) XMPP and web identity diverging (usernames must be JID-safe from day one, and XMPP must respect ban and friend rules). Mitigations are in the phase plan below.

## Key Findings

### Recommended Stack

Python 3.13 with FastAPI 0.165.0 and a single uvicorn 0.54.0 worker. SQLAlchemy 2.1.9 (`sqlalchemy[asyncio]`) with psycopg 3.3.9 as the one driver for both async app code and sync Alembic 1.20.1. PostgreSQL 18, with the volume mounted at `/var/lib/postgresql`. Server-side sessions with argon2 via pwdlib. Frontend: React 19.3.1, TypeScript pinned to 5.9.3 (openapi-typescript 7.13.0 peer-requires TS 5.x), Vite 8.4.0, react-router 8.5.3, TanStack Query 5.108.4, zustand 5.1.0, react-virtuoso 4.18.24, Tailwind 4.3.5, Radix UI 1.8.1. Tooling: uv, ruff, mypy, pytest, testcontainers, Biome, vitest, Playwright. XMPP: ejabberd 26.09.1 (includes the 26.07 PLAIN auth fix) and slixmpp 1.17.0. Mail: Mailpit v1.34.0 by default, aiosmtplib for real SMTP.

**Core technologies:**
- **FastAPI + Starlette WebSocket:** REST and WebSocket API, and the OpenAPI source for generated TypeScript types. No Socket.IO.
- **PostgreSQL 18 + SQLAlchemy 2.1 + psycopg 3:** one driver, keyset queries, unique constraints as the race-safe backstop.
- **Server-side session rows:** revocable per session. JWT is rejected because it cannot list or revoke sessions.
- **ejabberd 26.09.1:** the XMPP server (c2s, s2s, MUC, MAM). Python cannot credibly provide this.
- **slixmpp 1.17.0:** async XMPP client and component library for the load test and optional bridge.
- **react-virtuoso:** `firstItemIndex` and `followOutput` map onto the autoscroll and infinite-scroll rules.
- **Mailpit:** reviewer-visible reset mail on a documented port (MailHog is unmaintained).

Version rules: pin exact versions, never run `--workers N`, and do not use `latest` for TypeScript.

### Expected Features

**Must have (table stakes, mostly spec-mandated):**
- **Accounts:** register with a unique case-insensitive username (immutable, JID-safe) and email; sign in with "Keep me signed in"; sign out the current session only; Sessions screen whose revoke also closes live sockets; password change; reset by emailed single-use hashed token; account delete with cascade.
- **Presence:** online / AFK / offline per tab, aggregated per user (online if any tab is active within 60 s, AFK if all are idle, offline at zero connections), propagated under 2 s.
- **Contacts:** friend requests (by username or from a member list), accept/decline/cancel, remove friend, user-to-user ban; DMs only between friends with no ban either way.
- **Rooms:** public/private, catalog with search and member count, join/leave, owner/admin/member roles, make admin, delete message, remove equals ban, banned list with unban, settings edit, Manage Room modal with tabs.
- **Messages:** text up to 3 KB UTF-8, multiline, emoji; reply with quote (handles deleted originals); edit with "edited" marker; delete; persistent history with upward infinite scroll (10k+ messages); offline delivery via persistence plus unread markers; reconnect gap recovery; idempotent sends by client id.
- **Attachments:** button and paste upload, original filename preserved, 20 MB general / 3 MB image, authorized download that re-checks membership, `nosniff` and forced download for non-images.
- **UI:** classic layout (top menu, left sidebar, centre messages, bottom composer, right members list), smart autoscroll, server-authoritative unread counts.
- **Delivery:** `docker compose up` brings everything up with migrations, healthchecks and seed data behind an env flag; README with ports and credentials.

**Should have (cheap differentiators, pick 2-3):** typing indicators, tab-title unread count, drag-and-drop upload, desktop notifications, rate limiting on login, reset and send, committed load-test script.

**Defer (v2+):** message search, @mentions, thumbnails, federated rooms, XEP-0160/0198/0280/0313/0085 extras, reactions, threads, E2EE, object storage, moderation queues.

**Jabber support ladder (planning unit):**
- **J0-J1 (must ship):** login with web credentials; 1:1 messaging and presence between Jabber users (roster may map to friends).
- **J2 (strongly recommended):** public rooms as MUC.
- **J3 (must ship):** federation of 1:1 messages between two servers (`a.<domain>` to `b.<domain>`).
- **J4 (must ship):** load test, 50+ clients per side, bidirectional, with latency.
- **J5 (must ship):** admin screens for connections and federation stats, gated by a site-admin flag.
- **Stretch:** web-to-XMPP bridge (J4 in STACK.md, Level 2 in ARCHITECTURE.md), as a time-boxed spike with a go/no-go.

### Architecture Approach

Single origin through nginx, which serves the SPA and proxies `/api` and `/ws`, so cookies and the WebSocket handshake need no CORS. Backend layers: routers (validate, map errors) call services (business rules, commit then publish), which depend on one `policy.py` as the only authority for "may user X do Y". Policy is used by REST, WebSocket subscription, file download and XMPP. An in-process `ConnectionHub` holds sockets, topic subscriptions and bounded outbound queues. A `PresenceTracker` aggregates per-connection activity. Repositories use SQLAlchemy async. Attachments live under random UUID names on a volume and are streamed through an authorized route. Jabber sits at the edges: an extauth callback endpoint, a REST proxy for the admin dashboard, and nothing inside the core process.

**Major components:**
1. **nginx:** static SPA, `/api` and `/ws` proxy, WebSocket upgrade headers, long read timeout, 25 MB body cap.
2. **Policy module:** single authority for read, post, moderate and download decisions; unit-tested permission matrix.
3. **ConnectionHub:** registry of live sockets, server-driven topic subscriptions, bounded queue per socket, forced unsubscribe and close on ban, removal, delete and session revoke.
4. **PresenceTracker:** `{user: {conn: last_active}}`, derived status, 1 s sweep, emits transitions only.
5. **Chat core:** unified `chats` and `messages` tables for rooms and DMs; per-chat `seq` allocated under a row lock; keyset history on `(chat_id, seq)`; `last_read_seq` per member.
6. **Attachment store:** row with `storage_key`, size enforced while streaming, blobs deleted after commit, startup orphan sweep.
7. **ejabberd + extauth script + admin proxy** (Jabber phase only): external auth calls an internal, shared-secret endpoint that verifies the argon2 hash; the dashboard reads ejabberd `mod_http_api` through the backend.

Patterns to follow: REST for commands and WebSocket for events; commit then publish; server-driven subscriptions; per-chat `seq` as the sync cursor; one table family for rooms and DMs; server sessions with cookie auth for both HTTP and WebSocket; keyset pagination; blobs deleted after commit.

### Critical Pitfalls

1. **Clean-clone failures.** Backend starts before Postgres, migrations never run, a required `.env`, CRLF shell scripts, wrong architecture, the 1 MB nginx body default, `Secure` cookie over http. **Avoid:** `service_healthy` with `pg_isready`, `alembic upgrade head` in the entrypoint, inline compose defaults, `.gitattributes` with `*.sh text eol=lf`, `Secure` cookie as an env flag (off for http). Re-run `docker compose down -v` plus a fresh clone at every milestone.
2. **Authorization gaps beyond REST.** WebSocket sends, history, IDOR on ids, live subscriptions not updated on ban, `StaticFiles` for uploads. **Avoid:** one `policy.py`, hub unsubscribe on every membership change, an authenticated file route, all id lookups scoped by membership, permission-matrix tests.
3. **Presence per user, not per tab.** Closing one tab flips the user offline; frozen tabs never say goodbye. **Avoid:** a `user -> {conn: last_active}` aggregate, a server-side 1 s AFK sweep, WebSocket ping/pong for liveness, and a Playwright test with two browser contexts.
4. **Revocation impossible with JWT, or WebSocket hijacking.** No session rows means no Sessions screen; no Origin check means cross-site WebSocket hijacking. **Avoid:** a session table with hashed token and per-session socket close; validate `Origin` (reject `null`) before `accept()`; never `?token=` in the URL; WebSocket reconnect stops on 401.
5. **Ordering, duplicates and offline gaps.** Broadcast before commit; ids assigned at insert, so a lower id can commit later and be skipped by an `after_id` fetch; no client-side dedupe. **Avoid:** persist then publish; per-chat `seq` assigned under a row lock; client `client_msg_id` with a server-side unique constraint; resync via `after_seq` on reconnect and `visibilitychange`.

Also watch: argon2 and file I/O blocking the event loop (use `asyncio.to_thread`); a DB session held for the life of a WebSocket (open one per frame); XMPP identity not JID-safe at registration (usernames `^[a-z0-9._-]{3,32}$`, reserved names, lowercase-normalized); `OFFSET` history; invariants enforced only in the UI.

## Implications for Roadmap

Suggested phase structure, following the dependency order in ARCHITECTURE.md and the phase-to-pitfall mapping in PITFALLS.md:

### Phase 0: Foundation
**Rationale:** Everything depends on compose, config, migrations and proxy settings. Locking identity rules here is cheap now and expensive later, because the username is immutable.
**Delivers:** compose with `web` (nginx), `api` (FastAPI, migrates on start), `db` (healthcheck, volume at `/var/lib/postgresql`) and `mailpit`; env-based config; Alembic baseline; username and email constraints; `users.is_admin` and `users.xmpp_home_domain` columns; `.gitattributes`; clean-clone check.
**Addresses:** `docker compose up` from a clean clone, persistent volumes, mail catcher, README skeleton.
**Avoids:** Pitfalls 1, 15, 20, 28, 30.

### Phase 1: Auth and sessions
**Rationale:** Every later endpoint needs `current_user`, and the session table design (browser/IP, revoke) is fixed here.
**Delivers:** register; sign-in with persistent-cookie option; sign out current session; Sessions screen with revoke; password change; reset by hashed single-use token via Mailpit; basic login rate limiting; argon2 in a threadpool.
**Addresses:** Section A of FEATURES.md.
**Avoids:** Pitfalls 4, 5 (Origin check on WebSocket), 14 (hashing off the loop), 21, 29.
**Decisions to record:** "Keep me signed in" means a long-lived cookie when checked; password change keeps other sessions; reset revokes all sessions.

### Phase 2: Realtime spine and chat core
**Rationale:** The WebSocket gateway, hub and presence are the foundation for kick-on-revoke and later XMPP identity. Chat core is where the single-pipeline decision pays off. Build them together, because the cursor contract is costly to retrofit.
**Delivers:** hub with bounded queues and writer tasks; per-tab presence with activity pings and a 1 s sweep; per-chat `seq`; keyset history; send, edit, delete, reply (with deleted-original placeholder); unread counts from `last_read_seq` in one grouped query; reconnect resync with jittered backoff; idempotent `client_msg_id`; 3 KB byte check and NUL rejection; graceful-shutdown handling; one global demo chat.
**Uses:** FastAPI WebSocket, react-virtuoso, zustand, TanStack Query.
**Addresses:** presence, messaging, history, unread, reconnect.
**Avoids:** Pitfalls 2 (central policy from the start), 3, 6, 7, 8, 13, 14, 22, 23, 24, 27, 35.
**Research flag:** light. Verify react-virtuoso prop names and background-tab timer behaviour during implementation.

### Phase 3: Rooms, roles, bans and invitations
**Rationale:** Introduces membership, roles and bans. The policy module and hub unsubscribe are built or extended here and reused everywhere after.
**Delivers:** create; catalog and search (escaped, grouped counts); join; leave (owner cannot leave); roles via one service with a transition table; make admin; remove equals ban; banned list with unban; invitations with an accept inbox; settings edit; Manage Room modal; live `membership.revoked` events; room delete with disk purge after commit.
**Avoids:** Pitfalls 2, 9, 10 (cascade order), 25.
**Decisions to record:** only the owner bans or removes admins; changing public to private keeps members; invitations require acceptance; an unbanned user sees history again.
**Research flag:** standard patterns.

### Phase 4: Friends, user bans and DMs
**Rationale:** Friend acceptance creates the DM chat, so this depends on the chat model and the policy module. It is independent of rooms and can run in parallel if needed.
**Delivers:** friend requests by username and from member lists; accept, decline, cancel; remove friend; user-to-user ban (ends friendship, cancels requests both ways, freezes DM writes but keeps reads); `dm_allowed` checked on send, edit, delete, request and upload paths.
**Avoids:** Pitfall 12 (canonical pair rows, derived "frozen" state).
**Research flag:** standard patterns.

### Phase 5: Attachments
**Rationale:** Needs membership policy and messages; the room-delete cascade depends on it.
**Delivers:** multipart send-with-attachment (preferred over upload-then-reference); size enforced while streaming (20 MB, 3 MB for sniffed raster); UUID storage names; authorized download with `nosniff`, and `attachment` disposition for non-images; paste handler; inline image display; file card; orphan sweep.
**Avoids:** Pitfall 11 and Anti-pattern 5 (static mount).
**Research flag:** light. Verify streaming limits and content sniffing with a 20 MB upload through nginx.

### Phase 6: Account deletion, polish and scale checks
**Rationale:** Account delete needs rooms and attachments. Performance checks need realistic data.
**Delivers:** account delete (owned rooms and files purged; messages elsewhere kept, author shown as "deleted user"; sessions and sockets closed); wireframe match (labels, sidebar side, Manage Room tabs); autoscroll with a "new messages" pill; seed data behind an env flag (10k-message room, pending friend request); two or three differentiators; accessibility pass on modals and status glyphs; 10k-message and 300-socket checks with `pg_stat_activity`.
**Avoids:** Pitfalls 10, 26, 31, 33, 34.
**Research flag:** standard patterns.

### Phase 7: Jabber client access (J0-J1, and J2 as time allows)
**Rationale:** Built last and behind a profile. Needs the auth decision and the identity constraints from Phase 0.
**Delivers:** ejabberd container (derived image with python3 for the extauth script); `auth_method: [external]` with `auth_use_cache: false`; internal-only verify endpoint; 1:1 messaging and presence between Jabber users; roster optionally mapped to friends; MUC for public rooms if time allows. Self-signed TLS documented for reviewers. A policy decision is recorded: XMPP 1:1 must respect ban and friend rules, either through a server-side hook calling the backend or as an explicitly documented deviation.
**Avoids:** Pitfalls 15, 16 (integrate, do not build a server), 17 (TLS planning).
**Research flag:** deeper research or spike. Extauth protocol and version, Python in the ejabberd image, behaviour with 100 logins at once; fallback to the `register` and `change_password` API if extauth proves painful.

### Phase 8: Federation, load test and admin screens (J3-J5)
**Rationale:** Needs Phase 7 working on one node. Highest infrastructure risk.
**Delivers:** a second ejabberd (domain `b.<domain>`) with network aliases on one compose network; a throwaway CA or peer-scoped relaxed s2s TLS; an optional federation profile that never breaks the default `up`; a slixmpp load test (ramped logins, 50+ per side, bidirectional, delivered/sent and p50/p95/p99 reported, run via `compose run loadtest`); admin screens for connections, s2s links and per-domain counts behind `is_admin`, proxied through the backend.
**Avoids:** Pitfalls 17, 18 (protect the auth bridge with a short-TTL cache or a cheaper test hash profile), 19 (site-admin flag, 403 for non-admins).
**Research flag:** deeper research or spike. Docker DNS and dialback, self-signed certificate trust, and federation traffic statistics (LOW confidence: connection counts are verified, message counters are not).

### Phase 9 (optional stretch): Web-to-XMPP bridge
**Rationale:** The largest and least resolved scope risk. Only if Phase 8 is green.
**Delivers:** a time-boxed spike with a go/no-go. Preferred candidate: a gateway component on its own subdomain (`gw.<domain>`), so web users appear to Jabber clients as contacts and messages route to the component. Alternative: tail the `mod_mam` archive. Rejected: a custom ejabberd hook module and per-user shadow sessions.
**Research flag:** deeper research required (identity mapping, MUC impersonation limits, loop prevention). If the spike fails, ship Phases 7-8 and state the support level in the README.

### Phase Ordering Rationale

- Foundation and auth come first, because `current_user`, sessions, username rules and the compose contract are shared by everything.
- Realtime and chat core come before rooms and DMs, because the hub, policy and cursor contract are reused; retrofitting `seq` or per-tab presence is costly.
- Rooms come before DMs and attachments, because membership and bans are the policy inputs that attachments and DMs depend on.
- Jabber comes strictly last, because it must not destabilize the core and its identity rules depend on Phase 0 decisions.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 7 (Jabber auth):** extauth protocol and Python in the derived image; behaviour under login bursts.
- **Phase 8 (Federation):** Docker DNS, dialback, self-signed trust; federation message statistics have no verified source.
- **Phase 9 (Bridge, stretch):** identity mapping and MUC impersonation limits.
- **Phase 2 (light):** react-virtuoso prop names; browser background-tab timers.
- **Phase 5 (light):** streaming limits and content sniffing through nginx.

Phases with standard patterns (skip research-phase):
- **Phase 0 (Foundation), Phase 1 (Auth), Phase 3 (Rooms), Phase 4 (Friends/DMs), Phase 6 (Polish):** well-documented patterns with requirements already specified.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH for web, MEDIUM for XMPP | Versions and peer constraints checked against registry data on 2026-11-27. ejabberd extauth and federation options are MEDIUM. |
| Features | HIGH for core, MEDIUM for Jabber | Core is derived from the requirements document and is spec-mandated. Jabber ladder and dashboard data are MEDIUM. |
| Architecture | MEDIUM for web, LOW-MEDIUM for XMPP | Web patterns are established but not sourced per claim. XMPP extauth, s2s TLS and traffic statistics are LOW. |
| Pitfalls | MEDIUM | Mostly training knowledge and requirements text; items tagged `[verify]` in PITFALLS.md need spikes. |

**Overall confidence:** MEDIUM. The web core can be planned with confidence; Phases 7-9 need spikes before commitments.

### Conflicts resolved in this summary

- **DB driver:** ARCHITECTURE.md suggests asyncpg; STACK.md chose psycopg 3 (one driver for async and Alembic). Use psycopg 3.
- **Python version:** PITFALLS.md suggests 3.12-slim; STACK.md verified 3.13 (slixmpp wheels cover cp311-cp314). Use 3.13.
- **slixmpp version:** PITFALLS.md cites 1.14.x; STACK.md cites 1.17.0 from registry data. Use 1.17.0.
- **Ordering key:** PITFALLS.md suggests a global `BIGINT` id as cursor; ARCHITECTURE.md Pattern 5 shows a per-chat `seq` is required to avoid silent loss. Use per-chat `seq`.
- **Auth bridge:** PITFALLS.md suggests Prosody `mod_auth_http`; STACK.md and ARCHITECTURE.md chose ejabberd external auth. Use ejabberd; Prosody is the documented fallback.
- **Jabber ladder numbering:** FEATURES.md (J0-J5) and STACK.md (J1-J4) differ. This summary uses FEATURES.md's ladder with STACK.md's must-ship set.

### Gaps to Address

- **Reading of "use a Jabber library":** the chosen approach (ejabberd server container plus slixmpp tooling) may not match the reviewer's intent. Confirm with the user before Phase 7. If rejected, the fallback is a much smaller Python-only server with no real federation (pyjabber: 8 GitHub stars, no MUC or MAM).
- **XMPP bypass of spec rules:** XMPP 1:1 messaging can bypass the friends-only and "cannot contact in any way" ban rules (2.3.5, 2.3.6) unless ejabberd consults the backend. Decide and record in PROJECT.md before Phase 7.
- **Federation message statistics:** no verified counter. Options are `mod_mam` archive aggregation or load-test-side counting. Spike in Phase 8; the dashboard must not show hard-coded numbers.
- **Extauth in the derived image:** Python in the ejabberd Alpine image is unconfirmed (MEDIUM). Spike in Phase 7.
- **Postgres 18 volume path and react-virtuoso props:** from training knowledge, not re-verified. Check on the first `compose up` and during Phase 2.
- **Spec ambiguities to settle in the first discussion:** sidebar side (spec says right, wireframe says left: follow the wireframe); "Make admin" and room Settings (not in spec text: include); site-wide admin definition for J5 (add `is_admin`, seeded from env); what a deleted user's messages look like in other rooms and DMs (keep, shown as "deleted user"); invitation acceptance (required); password change revocation (keep other sessions) versus reset (revoke all).
- **Username rule:** pick the JID-safe charset (`^[a-z0-9._-]{3,32}$`, reserved names) in Phase 0. It is immutable, so it cannot be fixed later without a migration.
- **Email validation:** `email-validator` rejects special-use domains such as `.test` and `.local`. Reviewers may use such addresses; choose validation leniency deliberately and seed demo users on a normal domain.

## Sources

### Primary (HIGH confidence)
- `/Users/razmik.zakharyan/Desktop/Chat/.planning/reference/requirements-v4.txt`: spec sections 2.x, 3.x, 4.x, 7; wireframes.
- `/Users/razmik.zakharyan/Desktop/Chat/.planning/PROJECT.md`: constraints (compose, 300 users, mail catcher default, local FS uploads, Jabber after core).
- PyPI, npm, Docker Hub, GHCR and GitHub release metadata, fetched 2026-11-27: versions, Python and Node engines, peer dependencies.

### Secondary (MEDIUM confidence)
- https://docs.ejabberd.im/admin/configuration/authentication/: auth methods (no HTTP method; external, jwt, sql).
- https://docs.ejabberd.im/developer/ejabberd-api/admin-api/: `connected_users_info`, `incoming_s2s_number`, `outgoing_s2s_number`.
- https://ejabberd.hexdocs.pm/changelog.html: 26.09 and the 26.07 PLAIN auth fix.
- https://raw.githubusercontent.com/processone/ejabberd/master/CONTAINER.md: image name, UID 9000, `apk add` as root.
- https://docs.sqlalchemy.org/en/21/changelog/migration_21.html: asyncio extra, psycopg default.
- https://modules.prosody.im/mod_auth_http.html: fallback auth option (alpha).
- https://slixmpp.readthedocs.io/en/latest/: Python range, plugin list.
- https://github.com/fastapi-users/fastapi-users: maintenance mode.

### Tertiary (LOW confidence, needs validation)
- WebSocket cross-site hijacking guidance (search summaries, consistent across sources): Origin check requirement.
- ejabberd extauth protocol details (community scripts; developer guide not fully read): Phase 7 spike.
- Federation traffic counters and `mod_prometheus` (not confirmed): do not plan around them.
- XEP-0356 `mod_privilege` cannot receive copies of local messages (spec read by fetch): LOW.
- Training knowledge: passlib and bcrypt incompatibility, nginx defaults, LISTEN/NOTIFY 8000-byte limit, JID rules (RFC 7622).

---
*Research completed: 2026-11-27*
*Ready for roadmap: yes*
