# Phase 9: Jabber Client Access - Research

**Researched:** 2026-11-27
**Domain:** ejabberd 26.09.1 in docker compose (external auth, roster-locked friends-only filter, MUC mirror) + FastAPI internal endpoint and admin-API client + slixmpp smoke check
**Confidence:** HIGH for the ejabberd mechanics (every spike point probed in throwaway containers against `ghcr.io/processone/ejabberd:26.09.1` and read in the 26.09 source); MEDIUM for compose wiring and backend integration points that depend on Phases 2 to 8, which are not built yet.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Jabber sign-in and accounts
- **D-01:** ejabberd uses `auth_method: external`. A small Python script in the ejabberd image speaks the extauth protocol and asks the backend. The backend checks the password against `users.password_hash` with the same `verify_password` as web sign-in. There is one password store, so registration, change, reset and deletion apply to Jabber with no sync code, and accounts made before Phase 9 work at once. Only SASL PLAIN is offered; SCRAM is not possible. The documented fallback, if the spike fails, is internal auth synced through `mod_http_api` `register`, `change_password` and `unregister`. [XMPP-01, AUTH-09] [S-49] — **Reversibility:** costly — the fallback adds sync calls at registration, sign-in, change, reset and deletion and a different image.
- **D-02:** The backend answers two extauth questions: `auth` (is this password right) and `isuser` (does this account exist). `setpass` and `tryregister` are refused, so no Jabber client can create an account or change a password. `removeuser` answers true only when no web user has that username, so the D-15 cleanup can run after the web deletion and never removes a live account. The endpoint sits outside the `/api` path, which is the only backend path nginx proxies, and the backend publishes no host port. It also requires a shared secret from a Settings field whose default works with no `.env`. [XMPP-01, AUTH-09] [S-49]
- **D-03:** ejabberd does not cache credentials (`auth_use_cache: false`). `extauth_pool_size` is 4, equal to `PASSWORD_HASH_CONCURRENCY`. The shared hash pool stays at 4 slots and a queue of 64. So Jabber never makes the backend answer 503, and a burst of 100 logins queues inside ejabberd for a few seconds. A changed or reset password, or a deleted account, is refused at the next Jabber login. The spike times one argon2 verify against the extauth call timeout. [XMPP-01, AUTH-07, AUTH-08] [S-49]
- **D-04:** Wrong Jabber passwords are rate limited per username: 5 failures in 300 s, from the existing `LOGIN_FAILURE_LIMIT` and `LOGIN_FAILURE_WINDOW_SECONDS`. The key is `xmpp|<username>`, separate from the web limiter keyed by IP and email, which stays as Phase 1 built it. A blocked attempt is refused like a wrong password. A success clears the count. `mod_fail2ban` is off, because port publishing can show every host client as one address. [AUTH-12, XMPP-01] [S-49]
- **D-05:** Every Jabber account on server A is a web user. Accounts are created only through the shared user-creation service: registration, Phase 8 demo data, the Phase 10 site admin seed (10-CONTEXT D-22) and the Phase 10 bulk command. There are no ejabberd-only accounts on server A. The Phase 10 load test creates its server-A accounts with a backend CLI command that calls the same service, run by Phase 10's one-shot `loadtest-accounts` service built from the backend image (10-CONTEXT D-09, D-12). No setting weakens the sign-up rate limit. How server B gets accounts follows S-55. [XMPP-01, XMPP-06, DEPL-05] [S-49]

### ejabberd in the compose stack
- **D-06:** ejabberd starts with the plain `docker compose up`; there is no Jabber profile. Only one-shot tools sit behind a compose profile and run with `docker compose run --rm <service>`: the Phase 9 `xmpp-smoke` check and the Phase 10 load test. Server B follows the same rule as server A. [DEPL-01, XMPP-10] [S-50]
- **D-07:** Client port 5222 is published as `${XMPP_PORT:-5222}:5222`, so a clash on the host has the same escape as `WEB_PORT`. Port 5269 (s2s) and the HTTP admin API port are not published. The service is named `ejabberd` and has the network alias `a.chat.test`; Phase 10 names server B `ejabberd-b`. [XMPP-01, DEPL-01] [S-50, S-48]
- **D-08:** The ejabberd image is built by compose from `ghcr.io/processone/ejabberd:26.09.1`. It adds `python3`, the extauth script and the project's `ejabberd.yml`, and it runs as UID 9000. Vhost, conference host, auth method (external or internal), backend address and shared secret come from environment values, so the same image can serve server B under either S-55 option. [XMPP-10] [S-50, S-55]
- **D-09:** ejabberd keeps its own state in Mnesia on a named volume at `/opt/ejabberd/database`, with a stable node name. This state is a rebuildable copy: the web database stays the source of truth (K035). Phase 10 can still switch on SQL MAM for one module (`mod_mam` `db_type: sql`). [XMPP-10] [S-50, S-56]
- **D-10:** ejabberd waits for the backend to be healthy and has its own healthcheck. No service depends on ejabberd, so a Jabber failure never stops `docker compose up` or the web app. ejabberd restarts unless stopped. A broken ejabberd shows as unhealthy in `docker compose ps`, and the README tells reviewers to look there. [DEPL-01, XMPP-10] [S-50]

### Friend list as roster, and presence
- **D-11:** A user's Jabber roster, among accounts on `a.chat.test`, is exactly their web friend list, with subscription "both" on both sides. The backend writes it through the ejabberd admin API when a friend request is accepted, a friend is removed or a ban is placed. Clients cannot edit the roster or send subscription requests (`mod_roster` `access` denies them). The spike checks that outgoing subscription requests are blocked; D-21 drops any that get through. "Add contact" in a client fails; the README says to add friends in the web app. The spike checks that a roster item can be written for an extauth user who has never logged in. [XMPP-02, XMPP-04, FRND-01, FRND-06] [S-51, S-53] — **Reversibility:** costly — D-18 enforcement relies on the locked roster; opening it needs a custom stanza filter.
- **D-12:** Web presence comes from browser tabs only, as S-30 settled. A user connected only from a Jabber client shows offline on the web. [PRES-01, XMPP-02] [S-51]
- **D-13:** Jabber clients show a friend who uses only the web app as offline. Web and Jabber presence stay separate until a Phase 10 bridge. The README states both directions. [XMPP-02] [S-51]

### Web security events and live Jabber connections
- **D-14:** A password reset and an account deletion end all of the user's live Jabber connections, after commit. A password change keeps them, and the new password applies at the next Jabber login. This mirrors SESS-04 for web sessions. Because D-03 caches nothing, a client that reconnects with the old password is refused. A failed kick is logged and never fails the reset or the deletion. [SESS-04, AUTH-10, XMPP-01] [S-51]
- **D-15:** Account deletion also removes what ejabberd stores for that user: roster, offline queue and room affiliations. A user who later gets the same username inherits nothing. Research picks the admin command, since with external auth ejabberd's own account-removal hook does not run by itself. [AUTH-10] [S-51]
- **D-16:** The Sessions screen lists web sessions only. Jabber connections do not appear on it. The README says so. The site admin sees Jabber connections on the Phase 10 dashboard. [SESS-01, SESS-02] [S-51]
- **D-17:** "Sign out" and logging out a selected web session do not touch Jabber connections. Only D-14's events end them. [AUTH-06, SESS-02] [S-51]

### Friends-only and ban rule for local personal messages
- **D-18:** ejabberd enforces the rule from the roster. Rosters hold only the pairs `app/policy.py` allows: friends, and no ban either way (D-11). `mod_block_strangers` with `allow_local_users: false` and `drop: true` refuses a message with a body whose sender is not in the recipient's roster. Stock modules do not cover everything D-21 requires, so a small custom ejabberd filter module covers the rest; it also checks the roster, not the backend. The custom filter acts only on senders that are user accounts on the local vhost itself. A sender on any other domain, a subdomain included, is governed only by the `mod_block_strangers` `access` rule (D-19), so a domain admitted there passes both. The spike settles which stanzas need it, and research picks how the module is built into the D-08 image. An unfriend or ban takes effect as soon as the roster item is deleted. [XMPP-04, FRND-06, FRND-09] [S-53] — **Reversibility:** costly — the custom module adds an Erlang build step to the image.
- **D-19:** The `mod_block_strangers` `access` rule is the per-domain allowance point. In Phase 9 it lists no remote domain. The same rule can admit the Phase 10 bridge gateway subdomain when Phase 10 configures it; Phase 9 admits no gateway. Server-to-server traffic is refused in Phase 9 (`s2s_access` denies all), so no message leaves for or arrives from another server, including public servers on the internet. Phase 10 opens s2s for federation (XMPP-05) and decides what the access rule admits (S-62). [XMPP-04, XMPP-05] [S-53, S-62]
- **D-20:** A refused sender gets the stock XMPP error `policy-violation` with the text "Messages from strangers are rejected". [XMPP-04] [S-53]
- **D-21:** Between user accounts on `a.chat.test`, no stanza from a sender outside the recipient's roster reaches the recipient's client: no message of any type with or without a body (typing notifications included), no presence and no subscription request. Only queries the server answers itself, such as vCard and disco, pass. So a banned user cannot contact the user who banned them in any way (requirements-v4.txt §2.3.5), and non-friends cannot exchange personal messages (§2.3.6). The rule holds whatever directed presence either side sent; stock `mod_block_strangers` lets a message through once the recipient has sent directed presence to the sender, so the D-18 filter closes that path. Private messages inside a room are off (`allowpm: none`). A message to an offline recipient passes the same filter before ejabberd stores it; research confirms the offline hook in 26.09.1. Room traffic comes from the MUC service and is not affected. Mediated room invitations, the one MUC path that carries an occupant's text to a chosen user, are off (D-27). A direct invitation (XEP-0249) is a message between users and meets this filter. There are no accepted known limits; the spike checks each stanza kind. [XMPP-04, FRND-06, FRND-09] [S-53]
- **D-22:** The backend keeps ejabberd in step in two ways. First, the friend and ban services push roster changes for both users after commit; a failure is logged and the request still succeeds. Second, one reconcile task starts in the backend lifespan without blocking startup, retries until ejabberd answers, then repeats every 5 minutes. It derives the allowed pairs from `app/policy.py`, adds missing roster items and removes extra ones. It manages only roster items whose JID is a user on `a.chat.test`; items of any other domain, such as a Phase 10 bridge contact, stay in place. The same task reconciles room MUCs and outcasts (D-23, D-27). [XMPP-04, XMPP-03] [S-53, S-52]

### Public rooms as multi-user chats
- **D-23:** Every web public room has one persistent, public MUC, created by the backend through the admin API. Rename and description change update its title and description. Deleting the room destroys its MUC after commit (S-35). Making the room private destroys its MUC, and making it public again creates one. Private rooms never appear on the MUC service. The reconcile in D-22 creates missing MUCs and destroys stale ones. [XMPP-03, ROOM-05, ROOM-08, ROOM-09] [S-52]
- **D-24:** A mirrored room's address is `room-<chat_id>@conference.a.chat.test`. Its MUC title is the web room name and its MUC description is the web description. A rename changes only the title. A client browsing `conference.a.chat.test` sees the web names. [XMPP-03, ROOM-09] [S-52] — **Reversibility:** costly — addresses live in client bookmarks and in any Phase 10 bridge mapping.
- **D-25:** Web and Jabber room histories stay separate. The MUC shows only its own short join history. Web messages do not appear in the MUC, and Jabber room messages do not appear on the web. The README states this. This is a reading of XMPP-03: carrying messages across is XMPP-11, a separate time-boxed item (PROJECT.md Key Decisions); the user confirms it at phase verification. [XMPP-03, XMPP-11] [S-52]
- **D-26:** MUC presence is independent of web membership. Joining the MUC adds no web member and does not change the member count. Leaving the MUC changes nothing on the web. Any user may join unless banned from the room. [XMPP-03, ROOM-04] [S-52]
- **D-27:** A web room ban makes the user an outcast of the MUC, set after the ban commits and cleared after unban. An outcast is removed from the room at once and cannot rejoin. Web owners and admins get no MUC owner or admin rights; moderation stays on the web, and occupants cannot change room settings. Mirrored rooms are created with `allow_user_invites: false`, and no occupant is a moderator, so no occupant can send a mediated invitation. This keeps Phase 7 D-29: a banned user cannot invite the banner. [MOD-05, MOD-06, MOD-09, XMPP-03, FRND-06] [S-52, S-53]
- **D-28:** Jabber users cannot create rooms on `conference.a.chat.test`. Only the backend's admin API creates them, so the MUC room list matches the public catalog. [XMPP-03, ROOM-02] [S-52]
- **D-29:** Mirrored rooms are non-anonymous: every occupant sees the real address of the others. A nickname cannot hide which user is speaking. [XMPP-03] [S-52]

### Enabled Jabber feature set
- **D-30:** The config starts from the image's stock `ejabberd.yml` and turns off everything that bypasses web rules or is out of scope: in-band registration (`mod_register`), HTTP upload and its `/upload` handler, PubSub and `mod_avatar`, `mod_proxy65`, STUN/TURN and `mod_stun_disco`, the MQTT listener, `mod_push` and `mod_push_keepalive`, `mod_mam` and the room archive option, anonymous login and `mod_fail2ban`. MAM is dropped from the `.claude/CLAUDE.md` J1 must-ship list, because REQUIREMENTS.md v2 XMPP-14 defers the message archive and REQUIREMENTS wins. Roster, presence, offline storage, carbons, stream management, vCard, caps, privacy and blocking lists, private storage, MUC, disco, ping and the admin API modules stay on. Research checks the list against 26.09.1. [XMPP-02, XMPP-10]
- **D-31:** A message to an offline Jabber friend is stored and delivered at their next Jabber login (`mod_offline`), after the D-21 filter. Offline storage is pulled forward from v2 XMPP-14, because requirements-v4.txt §5 requires offline delivery. [XMPP-02, XMPP-04]

### Reviewer's Jabber client and proof of the criteria
- **D-32:** Port 5222 requires STARTTLS. The certificate is self-signed for the configured vhost and its conference host, both taken from D-08's environment values (`a.chat.test` and `conference.a.chat.test` on server A). It is generated at first start on the reviewer's machine, never committed, and kept on the D-09 named volume so clients prompt only once. Server A has no direct-TLS listener. Host port 5223 is server B's STARTTLS c2s port (10-CONTEXT D-03), not legacy direct TLS. [XMPP-01]
- **D-33:** The README Jabber section names the four settings any client needs: JID `<username>@a.chat.test`, the web password, connect host `localhost` and port 5222, and accepting the certificate once. It gives verified examples for Gajim (Windows, Linux) and Profanity (macOS, Linux). Only clients with no host override, such as Dino, get the fallback hosts line `127.0.0.1 a.chat.test conference.a.chat.test`. The section also covers browsing rooms at `conference.a.chat.test`, adding friends in the web app, the separate histories and presence, and `docker compose ps`. [XMPP-01, XMPP-03] [S-46]
- **D-34:** `docker compose run --rm xmpp-smoke` proves criteria 1 to 4 against the running stack, like `scripts/smoke.py`. It creates fresh run-stamped users, a friendship, a public room and a ban through the web REST API. Over XMPP it then checks: a wrong password is refused and the right one accepted; friends exchange a message and see each other's presence; a client joins the public room's MUC; a non-friend's message is not delivered; after a ban no message, typing notification, presence or subscription request is delivered either way; directed presence between non-friends opens no message path; an occupant's mediated room invitation is refused, so a banned user's invitation never reaches the banner; a message to an offline friend arrives at the next login. Negative checks wait a bounded time. It exits non-zero on any failure. One manual login with a real desktop client stays a UAT item for criterion 1. [XMPP-01, XMPP-02, XMPP-03, XMPP-04, XMPP-10]
- **D-35:** All slixmpp code lives in one top-level package with its own image: `pyproject.toml` and `uv.lock` pinning slixmpp 1.17.0, on `python:3.13-slim-trixie` with uv like the backend. One shared module (connect with host override and certificate trust, wait for a message) serves the Phase 9 smoke check and the Phase 10 load test. Where bridge code runs is S-57 (Phase 10); this decision does not forbid slixmpp in the backend for a bridge. [XMPP-10]

### Added in cross-phase reconcile
- **D-36:** One environment switch, on by default, controls local friends-only enforcement: the `mod_roster` lock (D-11), `mod_block_strangers` for local senders (D-18) and the custom filter (D-18, D-21). Server A always runs with it on, under either auth variant of D-01. Server B runs the same image with it off, so B's users manage their own rosters and message each other, as Phase 10 D-01 states. The switch is separate from the auth method, because the D-01 fallback runs server A with internal auth. It does not change s2s or the D-19 access rule. [XMPP-04, XMPP-05, XMPP-10] [S-50, S-55]

### Carried forward (locked before this discussion)
- S-48: JID localpart is the immutable username; same password as the web app; vhosts `a.chat.test` and `b.chat.test` with matching network aliases; c2s 5222 on the host, s2s 5269 internal (`.claude/CLAUDE.md` Jabber support levels and Federation topology; `.planning/REQUIREMENTS.md` AUTH-03, XMPP-01).
- The Jabber server is ejabberd 26.09.1 (at least 26.07 for the SASL PLAIN fix) in its own container; slixmpp 1.17.0 is the Python XMPP library; no XMPP server is written in Python; Prosody is plan B only (`.planning/PROJECT.md` Key Decisions; `.planning/REQUIREMENTS.md` XMPP-10 and Out of Scope).
- Personal messages from Jabber clients obey the friends-only and ban rules; a documented deviation is not an option (`.planning/PROJECT.md` Key Decisions).
- Usernames are already JID-safe: lowercase, `^[a-z0-9._-]{3,32}$` CHECK, unique, immutable; `admin` and `xmpp` are reserved (`backend/app/models/user.py`, `backend/app/schemas/user.py`, 01-CONTEXT D-07 and D-10).
- ejabberd `sql` auth and `jwt` auth are rejected (`.claude/CLAUDE.md` Auth bridge).
- Without the Phase 10 bridge, web chat and Jabber share accounts only (`.claude/CLAUDE.md` J1 to J4; `.planning/PROJECT.md` Key Decisions list the bridge as a separate time-boxed item). ROADMAP does not yet state this limit, as `.claude/CLAUDE.md` asks.
- The core must not depend on Jabber; a Jabber failure must not take down the web app (`.planning/PROJECT.md` Core Value; `.planning/research/ARCHITECTURE.md` Internal Boundaries).
- Outbound calls go through an async client class in `app/services/<target>_client.py` that raises a domain exception mapped to 503; a failure after commit is logged and never fails the request; every host, port, domain and timeout is a Settings field with a working default; tests patch outbound HTTP (`.claude/rules/fastapi-service-architecture.md`).
- Password hashing runs in a bounded pool: `PASSWORD_HASH_CONCURRENCY=4`, `PASSWORD_HASH_QUEUE_LIMIT=64`, 503 "Server is busy" when full (`backend/app/core/security.py`, `backend/app/core/config.py`).
- S-01: `chats`, `rooms(chat_id PK, name unique, description, visibility)`, `chat_members`, `dm_pairs`, `messages`; public rooms are the MUC source list, keyed by `chat_id` (Phase 2).
- S-06: every access decision is a function in `app/policy.py`; roster, outcast and room data written to ejabberd derive from it (Phase 2).
- S-10: `room_bans((chat_id,user_id) PK, banned_by, created_at)`; removal by an admin is a ban (Phase 2).
- S-30: web presence aggregates browser tabs; online, AFK after 60 s idle in every tab, offline with no socket (Phase 4).
- S-35: room deletion is one transaction plus after-commit cleanup (Phase 6).
- S-40: directed `user_bans`; friendship only on acceptance; a ban ends the friendship; can_post = friends and no ban either way, decided in `app/policy.py` for every entry point including Jabber (Phase 7).
- S-54: the site admin is a normal user with `users.is_admin`, seeded from env, so `admin` is also a Jabber login under the same rules (Phase 10).

### Aligned with phases discussed in parallel
- Phase 2 decided: room names use the username charset `a-z0-9._-`, 3 to 32 characters, lowercased by client and server; uniqueness is case-insensitive and a duplicate answers 409 "This room name is taken"; names display as "# name" and Phase 6 rename uses the same rules; the description is optional, single line, trimmed, at most 200 characters, NOT NULL with default '' [S-11] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-09, D-10). This phase builds on it: MUC addresses use `chat_id`, so the name charset is not needed; the MUC title is the web name and the MUC description the web description; a rename changes only the title (D-24).
- Phase 2 decided: catalog search is a case-insensitive substring match over name and description; the list is ordered by name, 50 per page; the member count is every `chat_members` row including the owner; a room the user is banned from stays listed with a disabled [Join] and "You are banned from this room", and the join API answers 403 with the same text [S-13] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-13, D-14, D-15, D-16). This phase builds on it: MUC disco lists every public room, the same set as the catalog (D-28); a room-banned user is an outcast and is refused on MUC join (D-27); MUC occupants do not change the web member count (D-26).
- Phase 2 decided: every Sessions row except the current one gets a [Log out] button with no confirmation, calling `DELETE /api/v1/sessions/{id}`; after commit the session's sockets close with 4401 and its tabs load `/login?session=ended` and show "Your session has ended. Sign in again."; Phase 2 says nothing about Jabber connections [S-23] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-07, D-39, D-40). This phase builds on it: D-16 keeps Jabber connections off the screen, and D-17 keeps web session logout from touching them.
- Phase 2 decided: room create and join each split into a write step that never commits and after-commit work; Phase 9 adds MUC creation for a public room to the create step's after-commit work; the Phase 8 seed runs the same after-commit work after its own commit [S-03, S-47] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-51). This phase builds on it: D-23 creates the MUC in that step; join needs no MUC step, because MUC presence is independent of web membership (D-26).
- Phase 7 decided: a dialog is read-only whenever the pair are not friends or either side has banned the other; no send, edit, delete, upload or typing; history and attachments stay readable; the server answers 403 "This conversation is read-only" and silently drops typing frames from a user who cannot post [S-41] (.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md, D-23, D-24, D-25, D-26). This phase builds on it: on Jabber the pair are outside each other's roster, so no message and no typing notification is delivered (D-18, D-21); edits and deletes do not exist over Jabber.
- Phase 7 decided: a user ban does not touch rooms; in one transaction it ends the friendship and deletes pending friend requests both ways and pending invitations from the banned user to the banner; it blocks dialog posting and friend requests both ways until unban, and the banned user cannot invite the banner; it is not announced to the banned user; a dialog counts toward the presence audience only while the pair are friends with no ban; unban does not restore the friendship; the action is called "Ban user", never "Block" [S-42] (.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md, D-14, D-27 to D-37). This phase builds on it: the roster item goes on unfriend or ban and does not come back on unban, so Jabber messages, presence and subscriptions between the pair stop (D-11, D-21, D-22); no MUC-level user-to-user blocking is added, as a ban does not touch rooms; mirrored rooms allow no mediated invitations (D-27), so no MUC invitation reaches the banner.
- Phase 8 decided: Delete account sits on `/profile` behind a password-confirmed dialog; after commit all sessions and sockets end with 4401; friendships, friend requests and user bans cascade, dialogs survive with "deleted user"; the username is retired forever through a `usernames` registry, pending user confirmation of that reading, while the email becomes free at once; a `user.deleted` event carries only the user id; Phase 9 owns the XMPP cleanup [S-45] (.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md, D-01 to D-14, D-38). This phase builds on it: the deletion service's after-commit work (08-CONTEXT D-38) is where D-14 ends Jabber connections and D-15 removes ejabberd data; D-15 leaves nothing behind, so a JID stays safe even under Phase 8's fallback that frees the name again.
- Phase 8 decided: the root README has fixed sections in this order: what it is, Quick start, Ports, Credentials, Demo data, Capacity check, Jabber, Interpretations and known limits; the Ports table lists host-published ports with their override variable [S-46] (.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md, D-28, D-29, D-30, D-31). This phase builds on it: a Ports row for 5222 with `XMPP_PORT` (D-07); the Jabber section holds client setup and the self-signed certificate note (D-32, D-33); separate histories and presence go under "Interpretations and known limits".
- Phase 8 decided: demo data comes only from `docker compose exec backend python -m app.seed`; it creates alice, bob, carol, dave and eve (`<name>@chat.test`, password `demo-pass`) through the shared user-creation code, one public room `general` owned by carol with all five as members and 10,500 bulk-inserted messages, and a pending friend request from bob to alice; no private rooms, dialogs, attachments or bans; after commit the seed runs the room-create after-commit step for `general`, where Phase 9 creates the MUC, with the D-22 reconcile as fallback [S-47] (.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md, D-15 to D-19, D-37). This phase builds on it: the demo users are Jabber logins such as `alice@a.chat.test` with `demo-pass` and no extra step; `general` gets its MUC from the D-23 room-create step, or within 5 minutes from the D-22 reconcile if ejabberd was not reachable; the pending request adds no roster item.
- Phase 10 decided: server B is a single ejabberd container `ejabberd-b` for `b.chat.test` that runs Phase 9's image with internal auth, its own named volume and no backend or web app; it starts with plain `docker compose up`, like A; it has no default accounts and in-band registration is off, so accounts are made with `docker compose exec ejabberd-b ejabberdctl register <user> b.chat.test <password>`; B's c2s is published on host port `${XMPP_B_C2S_PORT:-5223}`; dashboard and statistics show server A only [S-55] (.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md, D-01, D-02, D-03, D-04). This phase builds on it: D-08's env-driven image serves B with internal auth, D-36 turns off local friends-only enforcement on B, D-06's start rule applies to B, D-30 keeps in-band registration off, and D-32's certificate names follow B's vhost.
- Phase 10 decided: federation traffic counts come from server A's `mod_mam` archive (`default: always`, `db_type: sql` on the compose Postgres), while the rest of ejabberd stays in Mnesia; counts are one row per remote domain, "Messages in" and "Messages out", over "All time", "Last hour" and "Last 5 minutes", plus the s2s connection counts; Phase 10 adds `remove_mam_for_user` to Phase 9's account-deletion cleanup; clients incidentally get their own archive [S-56] (.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md, D-13, D-14, D-15, D-16). This phase builds on it: Phase 9 ships with `mod_mam` off (D-30) and Mnesia storage (D-09); Phase 10 switches the module on for server A and extends D-15.
- Phase 10 decided: the bridge is a time-boxed (half-day) slixmpp gateway component on `gw.a.chat.test` inside the backend process; it bridges personal dialogs only, web rooms are not bridged to MUC and room histories stay separate; dialog messages are sent to the partner's login JID from `<author>@gw.a.chat.test`, text only; a refusal returns `policy-violation` "Messages from strangers are rejected"; `gw.a.chat.test` is admitted in the D-19 access rule only if the bridge ships; a drop merges no bridge code [S-57] (.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md, D-24 to D-31). This phase builds on it: Phase 9 uses only `a.chat.test` and `conference.a.chat.test`, so the gateway subdomain is free; D-19 admits no gateway, and Phase 10 adds it only if the bridge ships; the D-18 custom filter does not act on subdomain senders, and the D-22 reconcile leaves gateway roster items in place; the refusal text matches D-20; room histories stay separate (D-25).
- Phase 10 decided: any user on the federated peer domain may send one-to-one messages to any local user with no friendship needed, symmetrically; local-to-local messages on A keep Phase 9's friends-only and ban rules; each server accepts s2s only with its peer domain, derived from the two vhost settings; users block remote senders through the XEP-0191 client block list; D-05 awaits user confirmation [S-62] (.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md, D-05, D-06, D-07, D-08). This phase builds on it: the peer domain is admitted in the D-19 `mod_block_strangers` `access` rule; the D-18 custom filter acts only on local-vhost senders, so peer-domain senders pass it; D-19's s2s refusal is what Phase 10 opens; D-30 keeps the blocking list module on, which the XEP-0191 block list needs.
- Phase 7 decided: accept, unfriend and ban are service functions that publish their events after commit: `friendship.created` on accept, `friendship.deleted` on unfriend and ban, `user_ban.created` to the banner; a ban writes the ban, ends the friendship and deletes pending requests in one transaction; unban removes only the ban; request create, accept, remove friend and ban each commit once and then run their after-commit work, where a failure only logs [S-40, S-42] (.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md, D-28, D-36, D-38, D-40). This phase builds on it: the D-22 roster push runs in the D-40 after-commit work of accept, remove friend and ban, adding the pair's roster items on accept and removing them on unfriend or ban; unban pushes nothing.
- Phase 6 decided: ban and removal (D-14), unban (D-16), settings changes including visibility (D-33) and room deletion (D-36) run their after-commit work in the same service function; D-36 names this phase's MUC destroy in the deletion's after-commit work, which Phase 8 account deletion also runs for each owned room [S-35] (.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md, D-14, D-16, D-33, D-36). This phase builds on it: D-27 sets the outcast after the ban commits and clears it after the unban commits; D-23 updates, destroys or creates the MUC after a settings change and destroys it after a deletion.

### Claude's Discretion
- Directory names for the ejabberd build context and the slixmpp package (ARCHITECTURE sketches `xmpp/` and `loadtest/`), and the compose profile name for `xmpp-smoke`.
- The internal endpoint path and secret header name, the extauth script's HTTP timeout, and the Settings field names.
- How ejabberd's admin API is limited to the compose network (`api_permissions` rule), and which API version is pinned for commands with two shapes such as `set_room_affiliation`.
- The ejabberd healthcheck command, how the stable node name is set, and the certificate's path on the D-09 volume; it is generated at first start.
- The roster group name, the exact command for D-15 cleanup, reconcile batching, and the smoke check's user count and wait time.

### Deferred Ideas (OUT OF SCOPE)
- Message archive (MAM), stream resumption, typing states and tested carbons for Jabber clients: v2 XMPP-14. Phase 10 switches on `mod_mam` on server A for its traffic statistics (S-56, 10-CONTEXT D-13, D-16), so clients there get their own archive as a side effect.
- Private rooms and invitations as members-only MUCs: XMPP-03 names public rooms only.
- Web users adding users of another server (v2 XMPP-12) and rooms across federation (v2 XMPP-13).
- Bridging room messages between web and MUC: Phase 10 bridge decides (S-57).
- Browser Jabber access over WebSocket or BOSH: not asked for.
- A trusted local CA so clients show no certificate warning: only if reviewers report trouble.
- Jabber presence shown on the web and web presence shown in Jabber: Phase 10 bridge, if built.
</user_constraints>

## Decisions awaiting user confirmation

The context says every option was chosen by the advisor in autonomous mode. These items are explicitly marked in 09-CONTEXT.md as awaiting the user:

| Item | Where | What the user confirms |
|------|-------|------------------------|
| D-25 separate web and MUC room histories | 09-CONTEXT D-25 ("the user confirms it at phase verification") | That XMPP-03 is met by joining the mirrored MUC without web history inside it |
| Retired usernames | 09-CONTEXT "Aligned with phases" (Phase 8 D-11, "pending user confirmation of that reading") | Phase 9 D-15 makes a re-used username inherit nothing either way, so Phase 9 does not depend on the answer |
| Peer-domain exemption from friends-only | 09-CONTEXT "Aligned with phases" (Phase 10 D-05, "awaits user confirmation") | Phase 9 only keeps the hook points (D-18 filter acts on local-vhost senders only; D-19 access rule) |

## Locked Decisions Contradicted by Evidence

No locked decision is unworkable. Two decisions state a mechanism that does not behave as written; the locked outcome still holds with the adjustment given. The planner should implement the adjustment, not change the decision.

1. **D-11 "Clients cannot edit the roster or send subscription requests (`mod_roster` `access` denies them)."**
   - Roster edits: confirmed refused (`not-allowed`) [VERIFIED: probe "client roster edit refused [not-allowed]"].
   - Subscription stanzas: **not stopped by `mod_roster access`.** The sender gets `forbidden` "Access denied by service policy", but `ejabberd_c2s:process_presence_out/2` still routes the stanza afterwards; the deny only skips the sender's `roster_out_subscription` hook [VERIFIED: ejabberd 26.09 `src/ejabberd_c2s.erl` `process_presence_out`; probe without the custom module: recipient received `subscribe`].
   - Consequence the decision text does not cover: a **friend** (inside the roster, so not a "stranger" in D-21's sense) can send `unsubscribe` / `unsubscribed` and the server rewrites both rosters. Probe: after `alice` sent both to friend `bob`, `get_roster` showed alice→bob `none` and bob→alice `from` [VERIFIED: probe "friend's unsubscribe/unsubscribed does not change rosters  [(['from'], ['none'])]" FAIL with a stranger-only filter].
   - Adjustment (verified): the D-18 custom module hooks `roster_in_subscription` and returns `{stop, false}` for **every** subscription presence whose sender is a user on the local vhost, friend or not. With it the same probe passes (`(['both'], ['both'])`) and stranger `subscribe` is not delivered. Rosters then change only through the admin API, which is what D-11 intends.
2. **D-02 "`removeuser` answers true only when no web user has that username, so the D-15 cleanup ... never removes a live account."**
   - `unregister` calls `ejabberd_auth:remove_user/2`, which calls the auth backend's `remove_user` inside `lists:foreach` (result ignored) and then **always** runs the `remove_user` hook (roster, offline, private, vCard, privacy, last, MUC affiliations, session kick) [VERIFIED: ejabberd 26.09 `src/ejabberd_auth.erl` lines 594-603; `src/ejabberd_admin.erl` `unregister/2` lines 928-935].
   - So the extauth `removeuser` answer does not gate the cleanup. The "never removes a live account" property holds only because the backend calls `unregister` solely from the account-deletion after-commit step. Keep D-02's answer (harmless), and do not rely on it as a guard.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| XMPP-01 | User can log in from a Jabber client with their web username and password | Extauth protocol and script verified (Spike S1); backend endpoint shape (Pattern 1); burst behaviour (S3); STARTTLS + per-install cert (S8); wrong password and unknown user refused (S1) |
| XMPP-02 | Jabber users on the same server can exchange one-to-one messages and see each other's presence | Admin-API roster writes give presence both ways and 0.10 s delivery (S4); offline storage after the filter (S6) |
| XMPP-03 | Public rooms can be joined from a Jabber client as multi-user chats | `create_room_with_opts` / `change_room_option` / `destroy_room` / outcast verified (S7); clients cannot create rooms; non-anonymous, persistent, public |
| XMPP-04 | Personal messages from Jabber clients obey the friends-only and ban rules | Stock gaps measured (S5); custom filter closes every tested stanza kind (S5); forged `type=error` stanzas are closed by an unprobed send-side hook (note under `mod_local_friends_only.erl`); live ban via `delete_rosteritem` (S4); subscription lock (contradiction 1) |
| XMPP-10 | ejabberd container; slixmpp for the Python XMPP code | Derived image build verified (S2); slixmpp 1.17.0 installs on `python:3.13-slim-trixie` (cp313 aarch64 wheel) and drives every probe |
</phase_requirements>

## Summary

Every spike point in STATE.md was settled with real probes. A derived image (`FROM ghcr.io/processone/ejabberd:26.09.1`, `apk add python3 openssl`, a compiled Erlang filter, config outside the image's `VOLUME /opt/ejabberd`) starts in about 1.3 s, authenticates through a 40-line stdlib extauth script against an HTTP endpoint, and admitted 100 parallel logins in 4.1 s with the backend never seeing more than 4 concurrent verifies (argon2 verify 0.064 s). The extauth call timeout is a hard-coded 30 s per call including the pool queue, so the planned 20 s HTTP timeout in the script fits.

Stock modules do **not** enforce D-21. With only `mod_block_strangers` (`allow_local_users: false`) and `mod_roster access: deny`, a non-friend still delivered an IQ to the recipient's client, chat-state (typing) messages, directed presence, a subscription request, and full chat messages once the recipient had sent directed presence to the sender. A 60-line custom module (`mod_local_friends_only`) on three hooks closes all of them, and the sender still gets the exact D-20 error (`policy-violation`, "Messages from strangers are rejected"). The module compiles inside the base image with the bundled Erlang (no extra build stage) when the release's `start_clean` boot file and `RELEASE_LIB` boot variable are passed.

Rosters, rooms and outcasts are driven entirely from the backend over `mod_http_api` on an unpublished port, limited by `api_permissions` to private IP ranges and an explicit command list. Four admin-API behaviours shape the backend design: `get_roster` hides pending-only items (use `process_rosteritems` to list), `process_rosteritems delete` bypasses the roster cache (use `delete_rosteritem`), `add_rosteritem` does not check that the account exists, and `create_room_with_opts` on an existing room answers 400 "Room already exists".

**Primary recommendation:** Build the image and config exactly as in "Code Examples" (verified, except the parts tagged [ASSUMED] there), keep config at `/opt/xmpp/ejabberd.yml` via `EJABBERD_CONFIG_PATH`, drop the stock unix-socket ctl listener (it makes about one fresh container in three fail to start), and implement the backend side as one internal endpoint, one `XmppClient` outbound class on `httpx.AsyncClient`, after-commit calls in the Phase 7/2/6/8 services, and one reconcile task.

## Project Constraints (from CLAUDE.md)

- Backend layering: endpoint, service, repository; services commit once and run after-commit work; a failure after commit is logged and never fails the request (`.claude/rules/fastapi-service-architecture.md` Errors, Outbound calls).
- Outbound clients live in `app/services/<target>_client.py` as a class holding address and timeout from Settings, use async clients only (`httpx.AsyncClient`), and raise a domain exception mapped to 503.
- Every env var is a typed Settings field with a default that works with no `.env`; every host, port, domain and timeout is a setting.
- Every access decision is a function in `app/policy.py`; Jabber roster and outcast rows derive from it (S-06).
- Every route declares `response_model`; every route depends on `current_user` except register, sign in, password reset and `/health`. The extauth endpoint is a further exception guarded by a shared secret; record the deviation (K001). Record a second K001 deviation: the endpoint lives in `app/api/internal/xmpp.py`, not `app/api/v1/endpoints/`, and `main.py` gets a second `include_router`, because the route must stay outside the `/api` path that nginx proxies (Pattern 1).
- Tests mirror `app/`, use the savepoint `db` fixture on a throwaway Postgres container, and patch outbound HTTP; a test that reaches a real service is broken.
- Lifespan workers: name the task, report unexpected exits, cancel and await on shutdown (skill "Lifespan and workers").
- One uvicorn worker; no Redis or broker.
- Comments: none unless a non-obvious why, max 1-2 lines; no docstrings beyond one-line migration titles; no lint suppressions (K016, K025).
- No lazy imports (K012); no defensive `getattr` on typed fields (K013); no single-use helpers (K008).
- Reuse before adding (K009, K010): reuse `verify_password`, `DUMMY_HASH`, `RateLimiter`, the `mail_client.py` client pattern, `scripts/smoke.py` helpers.
- Never run docker compose in the repo root during research; commits carry no AI attribution (K026, user memory).
- Python 3.13 images, uv with locked deps, ejabberd 26.09.1, slixmpp 1.17.0 (`.claude/CLAUDE.md` stack table).

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Password check for Jabber login | API / Backend (internal endpoint) | ejabberd extauth script (transport only) | One password store and one limiter; the script holds no logic (D-01, D-02) |
| Per-username Jabber failure limit | API / Backend | — | Extauth protocol carries no client IP; only the backend sees all attempts (D-04) |
| Friends-only and ban enforcement for stanzas | ejabberd (custom module + `mod_block_strangers`) | Backend (writes rosters from `app/policy.py`) | Stanza routing happens only in ejabberd; the decision data comes from the web DB (D-18, D-22) |
| Roster, MUC and outcast state | Database (web Postgres) as source of truth | ejabberd Mnesia as rebuildable copy | K035; reconcile repairs drift (D-09, D-22) |
| Sync after friend, ban, room and account changes | API / Backend (after-commit work in services) | Reconcile task in lifespan | Commit first, then push; failures logged (D-22) |
| Session kick on reset/delete | API / Backend → ejabberd admin API | — | `kick_user` / `unregister` (D-14, D-15) |
| TLS for c2s | ejabberd container (cert generated at first start) | Named volume | Per-install key, never committed (D-32) |
| Criteria 1 to 4 proof | One-shot slixmpp container (`xmpp-smoke`) | Web REST API for setup | D-34, D-35 |

## Spike Results

Lab: everything ran under `/private/tmp/claude-501/-Users-razmik-zakharyan-Desktop-Chat/aa68a31b-1289-4e40-a25d-ec02ab8bf916/scratchpad/research-p09/lab` with containers `research-p09-*` on network `research-p09-net`, no published ports. A stdlib Python mock stood in for the backend endpoint, using `pwdlib[argon2]==0.4.2` with `PasswordHash.recommended()` and a `threading.Semaphore(4)` like `run_in_slot`. Client checks were slixmpp 1.17.0 scripts in `python:3.13-slim-trixie`. All containers, the network, the named volumes and the lab's anonymous volumes were removed afterwards. Raw results: `/private/tmp/claude-501/-Users-razmik-zakharyan-Desktop-Chat/aa68a31b-1289-4e40-a25d-ec02ab8bf916/scratchpad/research-p09/lab-results.txt`.

| # | Spike point | Command / probe | Result |
|---|-------------|-----------------|--------|
| S1 | Extauth protocol | Script reads 2-byte big-endian length + `op:user:server[:password]`, writes `struct.pack(">HH", 2, 0 or 1)`; `auth_method: external`, `auth_use_cache: false`, `extauth_pool_size: 4` | Wrong password refused, unknown user refused, right password accepted. Of the mechanisms slixmpp supports, only PLAIN was offered ("No appropriate login method" after a PLAIN failure); this does not show the full list, and 26.09 also advertises X-OAUTH2 unless it is disabled (Pitfall 11). Source: command is `str:join(Args, ":")`, reply must be `[0, N]` with N 0/1, `CALL_TIMEOUT` = 30 s per call including the wait for a pool worker; a timed-out worker is restarted [VERIFIED: 26.09 `src/extauth.erl`] |
| S2 | Python and a custom module in the derived image | `apk add --no-cache python3 openssl`; compile with the release's own Erlang (`compile.sh` below) | Python 3.14.10 from Alpine 3.24.3; module compiles with `-include_lib("xmpp/include/xmpp.hrl")` and loads from `/opt/ejabberd-26.09/lib/ejabberd-26.9.0/ebin`. Plain `erlc` fails (`'cannot get bootfile','no_dot_erlang.boot'`), then `'cannot expand $RELEASE_LIB in bootfile'` until `-boot_var RELEASE_LIB` is passed |
| S3 | Login burst | 100 accounts, 100 parallel slixmpp logins | `100/100 in 4.1s`; backend max concurrent verifies 4; one argon2 verify `0.064s` (Apple Silicon, arm64 native) |
| S4 | Roster written for a never-logged-in extauth user; presence; live ban | `POST /api/add_rosteritem` (groups list, `subs: both`) for both directions before either user ever logged in; then both log in; then `delete_rosteritem` both directions while online | Roster present; each sees the other's presence; message delivered in 0.10 s; after delete: no message either way, no presence, typing and `subscribe` not delivered. `add_rosteritem` also succeeded (`(200, 0)`) for `ghost`, an account `isuser` denies: it does not check existence |
| S5 | Each stanza kind from a non-friend (D-21), stock modules only vs with `mod_local_friends_only` | IQ to full JID, chat message with body, chat state only, directed presence, `subscribe`, XEP-0249 direct invite, and a message after the recipient sent directed presence to the sender | **Stock only:** IQ answered by client, chat state delivered, presence and `subscribe` delivered, messages after directed presence delivered; only the plain body message was refused. **With the module:** every tested kind refused (forged `type=error` stanzas were not tested: `lab_checks.py` filters `type=error` out of its inbox and presence checks; see the note under `mod_local_friends_only.erl`); sender gets `policy-violation` "Messages from strangers are rejected" for messages, `service-unavailable` for the IQ, `forbidden` "Access denied by service policy" for its own `subscribe` |
| S6 | Offline path (D-31) | Friend and non-friend message an offline user; user logs in | Friend message delivered at login; non-friend message not stored; sender gets the D-20 error. Hooks: `offline_message_hook` — `mod_block_strangers` at 25, custom at 30, `mod_offline:store_packet` at 50 [VERIFIED: 26.09 source] |
| S7 | MUC mirror | `create_room_with_opts` (title, description), client disco + join, client join of a non-existing room, groupchat, mediated invite, `set_room_affiliation ... outcast`, rejoin, `change_room_option` title/description, `destroy_room` | Disco lists `('room-1@conference.a.chat.test', 'general (0)')`; features `muc_nonanonymous, muc_persistent, muc_public`; join ok; client room creation refused; groupchat delivered; invite refused `not-allowed` "Invitations are not allowed in this conference"; outcast removed at once and cannot rejoin; rename visible in disco; destroy removes occupants and the disco item. A second `create_room_with_opts` on the same room: `(400, '"Room already exists"')` |
| S8 | Certificate at first start | Entrypoint generates `server.pem` with `openssl req -x509 ... -addext subjectAltName=DNS:a.chat.test,DNS:conference.a.chat.test` when absent | `subject=CN=a.chat.test`, SAN both names, 10 years; file survived four container recreations on the same named volume. slixmpp with `ssl.create_default_context(cafile=server.crt)` and hostname check: "session started with verified cert" |
| S9 | Account cleanup command (D-15) | `unregister` for a user whose web row is gone | Live session ended; own roster cleared; MUC outcast affiliation cleared. **Other users' roster items pointing to the deleted user remained** (`dave` still had `alice`, `both`), because the custom module stops the unsubscribe presences `mod_roster:remove_user` sends. `process_rosteritems` with `contacts=alice@a.chat.test` lists them; `delete_rosteritem` removes them cache-safely |
| S10 | Kick (D-14) | `POST /api/kick_user` | `(200, 'Kicked sessions: 1')`; client disconnected |
| S11 | Backend down | Mock stopped, three logins | All refused in 1.3 s total; stderr line `extauth: auth failed: <urlopen error [Errno -2] Name does not resolve>` appears in `docker logs` |
| S12 | Env-driven image (D-08, D-36, server B) | `EJABBERD_MACRO_HOST=b.chat.test EJABBERD_MACRO_AUTH_METHOD=internal` with `AUTH_METHOD: external` also in `define_macro` | Env macro wins: `ejabberdctl register bob2 b.chat.test pw123` → "User bob2@b.chat.test successfully registered". Mechanism: `EJABBERD_MACRO_<NAME>` env vars are YAML-decoded macros [VERIFIED: 26.09 `src/ejabberd_config.erl` `get_additional_macros/0`] |
| S13 | Start without the stock unix ctl socket listener | 4 fresh containers | 4/4 started in 1.33-1.35 s; `ejabberdctl status` works. With the stock `unix:../sockets/ctl_over_http.sock` listener, 2 of about 5 fresh containers died with `failed_to_start_child ... set_definitive_udsocket ... {error, enoent}` (see Pitfall 2) |
| S14 | Admin-API restriction | `get_offline_count` (not in the `what` list) from the client container | `403 {"code":32,"message":"AccessRules: Account does not have the right to perform the operation."}` |
| S15 | Stable node name and Mnesia reuse (D-09) | Container removed and re-created 6 times on one named volume | Rosters, rooms and outcasts persisted; node name is `ejabberd@localhost` by default (`ERLANG_NODE_ARG` default in `/usr/local/bin/ejabberdctl`) so no hostname dependence |

STATE.md spike "Jabber starts with plain `docker compose up` or behind a profile": decided by D-06 (plain up). Evidence supporting it: ejabberd needs no backend at boot (extauth is called only at login), starts in about 1.3 s, and a backend outage only refuses logins (S11).

## Standard Stack

### Core
| Component | Version | Purpose | Why Standard |
|-----------|---------|---------|--------------|
| `ghcr.io/processone/ejabberd` | 26.09.1 (label `26.09.1--arm64`, digest `sha256:1842577c...`, Alpine 3.24.3, Erlang/OTP 28, Elixir 1.19.6) | XMPP server | Locked (S-48, XMPP-10) [VERIFIED: docker pull + image inspect] |
| Alpine `python3` | 3.14.10 (apk) | Runs the extauth script | Stdlib only; no pip in the ejabberd image [VERIFIED: probe] |
| Alpine `openssl` | apk | First-start self-signed cert | The image has no `openssl` binary [VERIFIED: `sh: openssl: not found`] |
| slixmpp | 1.17.0 (released 2026-07-08, `requires_python >=3.11`, wheels cp311-cp314 manylinux2014/musllinux_1_2 x86_64+aarch64) | Smoke check client; shared module for Phase 10 | Locked [VERIFIED: PyPI JSON API; pip install in `python:3.13-slim-trixie` succeeded] |
| httpx | 0.29.0 (already in `backend/uv.lock` as a dev dependency) | Async client for `mod_http_api` | Rule file names `httpx.AsyncClient`; must move from `[dependency-groups] dev` (`backend/pyproject.toml` line 24 `"httpx==0.29.0",`) to `dependencies` [VERIFIED: backend/pyproject.toml:5-25, backend/uv.lock:414-415 `name = "httpx"` `version = "0.29.0"`] |

### Supporting
| Item | Purpose | When to Use |
|------|---------|-------------|
| `httpx.MockTransport` (part of httpx) | Patch outbound admin-API calls in backend tests | Tests of `XmppClient` and reconcile; no extra test library [ASSUMED: API present in 0.29.0] |
| `python:3.13-slim-trixie` + uv 0.13.10 | Image for the `xmpp/` slixmpp package (D-35) | Same pattern as `backend/Dockerfile` lines 1-6 |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| In-image compile of the module | Multi-stage build on `erlang:28-alpine` | Extra image pull and version matching; the in-image compile works (S2) |
| Script HTTP via stdlib `urllib` | `requests`/`httpx` in the ejabberd image | Needs pip in Alpine (PEP 668 blocks system pip); stdlib is enough |
| `delete_rosteritem` per pair | `process_rosteritems delete` bulk | Bulk delete leaves stale entries in the roster cache, so the filter still sees friends (Pitfall 4) |

**Installation:**
```bash
# backend: move httpx from dev group to runtime dependencies, then
cd backend && uv lock && uv sync
# xmpp package (new, its own pyproject + uv.lock)
uv add "slixmpp==1.17.0"
```

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| slixmpp 1.17.0 | PyPI | release 2026-07-08 (project years old; 1.8.x-1.17 history) | unknown to the seam | none in PyPI metadata (`project_urls: None`) | SUS (`unknown-downloads`, `no-repository`) | Keep; locked by project decision. Planner adds `checkpoint:human-verify` before the first `uv add` |
| httpx 0.29.0 | PyPI | 0.29.0 published 2026-11-26 | unknown to the seam | github.com/encode/httpx | SUS (`too-new`, `unknown-downloads`) | Keep; already locked in `backend/uv.lock` from Phase 1. Planner adds `checkpoint:human-verify` before promoting it to a runtime dependency |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** `slixmpp` [WARNING: flagged as suspicious — verify before using.], `httpx` [WARNING: flagged as suspicious — verify before using.]
No npm packages; no postinstall scripts apply.

## Architecture Patterns

### System Architecture Diagram

```
Jabber client (host)                                   Web browser
   | STARTTLS c2s, localhost:${XMPP_PORT:-5222}              | /api via nginx
   v                                                      v
+------------------- ejabberd (a.chat.test) ----------+  +-------------- backend (FastAPI) --------------+
| SASL PLAIN -> extauth pool (4 x python3 script) ----+--+-> POST /internal/xmpp/auth (secret header)     |
|                                                     |  |     -> RateLimiter xmpp|<username>            |
| stanza in -> privacy -> user_receive_packet hooks:  |  |     -> users.get_by_username -> verify_password|
|   25 mod_block_strangers (body msgs, local senders) |  |                                                |
|   30 mod_local_friends_only (everything else)       |  | friend/ban/room/reset/delete services          |
|   -> deliver | drop + policy-violation to sender    |  |   commit -> after-commit XmppClient calls -----+
| offline_message_hook 25/30 -> mod_offline 50        |  | lifespan reconcile task (every 300 s) ---------+
| roster_in_subscription 30: drop all local subs      |  |   policy.py pairs/rooms/bans vs admin API      |
| mod_http_api :5281 /api (api_permissions: IPs+cmds)<+--+-----------------------------------------------+
| Mnesia on named volume (roster, MUC, offline, cert) |  |   Postgres = source of truth                   |
+-----------------------------------------------------+  +------------------------------------------------+
        ^ 
        | docker compose run --rm xmpp-smoke (slixmpp; REST setup through http://web)
```

### Recommended Project Structure
```
xmpp/
├── ejabberd/              # build context: Dockerfile, ejabberd.yml, extauth.py, entrypoint.sh,
│                          #   compile.sh, mod_local_friends_only.erl
└── client/                # slixmpp package (D-35): pyproject.toml, uv.lock, Dockerfile,
    └── <pkg>/             #   shared connect/trust/wait module + smoke entry point
backend/app/
├── api/internal/xmpp.py   # extauth endpoint, mounted outside /api (no current_user, secret dependency)
├── schemas/xmpp.py        # XmppAuthRequest (op enum, username, password), XmppAuthResult
├── services/xmpp_client.py# XmppClient(httpx.AsyncClient) + XmppUnavailable
├── services/xmpp_sync.py  # reconcile loop + diff (policy-derived pairs, rooms, outcasts)
└── repositories/user.py   # + get_by_username
```
Directory and module names are Claude's discretion. Service, schema and repository files follow the rule file's layer table; the endpoint location and its separate `include_router` in `main.py` do not (K001 deviation, Project Constraints).

### Pattern 1: Extauth endpoint (backend)
**What:** One POST route outside `/api` answering `auth`, `isuser`, `removeuser` with `{"result": bool}`; header secret compared with `secrets.compare_digest`; every other op is refused by the script before it reaches the backend.
**Logic for `auth` (mirrors `AuthService.login`, backend/app/services/auth.py:86-105):** key `f"xmpp|{username}"`; if `limiter.retry_after(key)` → `False` without hashing; `limiter.record(key)`; `user = await user_repository.get_by_username(db, username=username.lower())`; `ok = await verify_password(password, user.password_hash if user else DUMMY_HASH)`; on the `run_in_slot` 503 `HTTPException`, `limiter.refund(key)` and re-raise (the script then answers false); on success `limiter.clear(key)`.
Existing values: `LOGIN_FAILURE_LIMIT: int = 5` and `LOGIN_FAILURE_WINDOW_SECONDS: int = 300` [VERIFIED: backend/app/core/config.py:16-17]; `PASSWORD_HASH_CONCURRENCY: int = 4`, `PASSWORD_HASH_QUEUE_LIMIT: int = 64` [VERIFIED: backend/app/core/config.py:33-34]; `hash_slots = asyncio.Semaphore(settings.PASSWORD_HASH_CONCURRENCY)` [VERIFIED: backend/app/core/security.py:13]; `DUMMY_HASH = password_hash.hash(secrets.token_urlsafe(16))` [VERIFIED: backend/app/core/security.py:12].
**Mounting:** `app.include_router(api_router, prefix=settings.API_V1_STR)` is the only router today [VERIFIED: backend/app/main.py:13]; nginx proxies only `location /api/` and `location /mailpit/` [VERIFIED: frontend/nginx.conf:5,12]. A second `include_router` for the internal router (no prefix under `/api`) keeps it unreachable from the host.

### Pattern 2: Admin-API client (backend)
**What:** `app/services/xmpp_client.py` with `class XmppUnavailable(Exception)` and `class XmppClient` holding `base_url` and timeout from Settings, same shape as `MailClient` (backend/app/services/mail_client.py:9-50). One `call(command, **args)` POSTs JSON to `f"{base}/{command}"`; non-200 or `httpx.HTTPError` → `XmppUnavailable`.
**Verified request shapes** (default API version = latest; `-define(DEFAULT_API_VERSION, 1000000)` [VERIFIED: 26.09 `src/mod_http_api.erl`:42]):
| Command | JSON body | Answer seen |
|---------|-----------|-------------|
| `add_rosteritem` | `{"localuser","localhost","user","host","nick","groups":[...],"subs":"both"}` | `0` |
| `delete_rosteritem` | `{"localuser","localhost","user","host"}` | `0` |
| `process_rosteritems` | `{"action":"list","subs":"both"|"any","asks":"any","users":"any","contacts":"any"|"<jid>"}` | `[{"contact":..,"user":..}]` |
| `get_roster` | `{"user","host"}` | items with `subscription`, `pending` (hides pending-only items) |
| `kick_user` | `{"user","host"}` | `"Kicked sessions: 1"` |
| `unregister` | `{"user","host"}` | `""` |
| `create_room_with_opts` | `{"room","service","host","options":[{"name":"title","value":..},{"name":"description","value":..}]}` | `0`; existing room → 400 `"Room already exists"` |
| `change_room_option` | `{"room","service","option","value"}` | `0` |
| `destroy_room` | `{"room","service"}` | `0` |
| `set_room_affiliation` | `{"room","service","user","host","affiliation":"outcast"|"none"}` (v3 shape) | `0` |
| `get_room_affiliations` / `get_room_options` | `{"room","service"}` | lists / option map |
| `muc_online_rooms` | `{"service"}` | `["room-1@conference.a.chat.test"]` |
Pin the shape: set `mod_http_api: default_version: 3` (every command used has its highest version ≤ 3 in 26.09: `set_room_affiliation` v3, `kick_user` v2, `add_rosteritem` v1) [VERIFIED: command records in 26.09 `mod_admin_extra.erl`, `mod_muc_admin.erl`, `ejabberd_sm.erl`; the pin itself ASSUMED, not probed].

### Pattern 3: After-commit sync points
| Service (phase) | After commit | Commands |
|-----------------|--------------|----------|
| Friend accept (Phase 7 D-40) | add both directions | `add_rosteritem` ×2 |
| Remove friend, ban (Phase 7 D-40) | remove both directions | `delete_rosteritem` ×2 |
| Unban | nothing (D-22) | — |
| Room create public (Phase 2 D-51), seed (Phase 8) | create MUC | `create_room_with_opts` (400 "Room already exists" = success) |
| Rename / description (Phase 6 D-33) | title / description | `change_room_option` |
| Visibility private / public (Phase 6 D-33) | destroy / create | `destroy_room` / `create_room_with_opts` |
| Room delete (Phase 6 D-36) | destroy | `destroy_room` |
| Room ban / unban (Phase 6 D-14, D-16) | outcast / none | `set_room_affiliation` |
| Password reset (`confirm_password_reset`, backend/app/services/auth.py:171-183) | kick | `kick_user` |
| Account deletion (Phase 8 D-38) | kick + cleanup | `unregister`, then `process_rosteritems list contacts=<jid>` and `delete_rosteritem` for each item found |
Each call is wrapped so `XmppUnavailable` logs a warning and the request still succeeds (rule file Errors).

### Pattern 4: Reconcile task (D-22)
1. Allowed pairs from `app/policy.py` data: friendships with no ban either way, both directions, usernames only.
2. `process_rosteritems list subs=both` → present-and-correct set; `process_rosteritems list subs=any` → every item including pending-only ones.
3. Add `allowed - both_set` with `add_rosteritem`; delete `(any_set - allowed)` restricted to items where both user and contact are on the vhost (leave `gw.a.chat.test` and peer-domain items) with `delete_rosteritem`.
4. Rooms: desired `room-<chat_id>` for public rooms vs `muc_online_rooms` (all persistent rooms are loaded: `preload_rooms` default true [VERIFIED: 26.09 `mod_muc.erl` `mod_options`]); create missing, destroy extra `room-\d+`, compare title/description via `get_room_options`.
5. Outcasts: `get_room_affiliations` per mirrored room vs `room_bans` users.
6. Loop: start in lifespan as a named task; first pass retries until ejabberd answers; then every 300 s; cancel and await on shutdown.

### Anti-Patterns to Avoid
- **Config under `/opt/ejabberd/conf`:** the image declares `"Volumes":{"/opt/ejabberd":{}}` [VERIFIED: image inspect]; a rebuilt config there is hidden by the old container's anonymous volume when compose recreates the container [ASSUMED: compose copies anonymous volumes on recreate]. Use `/opt/xmpp/ejabberd.yml` + `EJABBERD_CONFIG_PATH` (verified).
- **Using the stock `server.pem`:** it is baked into the image (dated Oct 23 13:31) and identical on every machine; generate per install (S8).
- **Relying on `mod_roster access` to stop subscriptions** (contradiction 1).
- **`process_rosteritems action=delete` for bans or cleanup** (Pitfall 4).
- **Keeping the stock `admin` ACL / `EJABBERD_MACRO_ADMIN`:** the container script invents a random `<hex>@HOST` admin when unset [VERIFIED: /usr/local/bin/ejabberdctl lines 2-21]; with external auth that is a web-registrable username. Define no admin ACL in Phase 9.
- **Authorizing in the extauth script:** the script only transports; the limiter and password check stay in the backend.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Stranger blocking for body messages | Own body check | `mod_block_strangers` (`allow_local_users: false`, `drop: true`) | Stock error text matches D-20 exactly |
| Session kick on reset | Own XMPP session tracking | `kick_user` | One call, verified |
| Account cleanup in ejabberd | Per-module deletes | `unregister` (runs every `remove_user` hook incl. MUC affiliations and `disconnect_removed_user`) + `delete_rosteritem` for reverse items | Verified (S9) |
| Roster write | XMPP roster IQ from a bot | `add_rosteritem` / `delete_rosteritem` | Cache-safe, works for never-logged-in users |
| Room lifecycle | A MUC bot owner | `create_room_with_opts`, `change_room_option`, `destroy_room`, `set_room_affiliation` | No owner needed; occupants cannot reconfigure |
| TLS for test clients | Disable verification | `ssl.create_default_context(cafile=server.crt)` with hostname check | Verified; connect host `a.chat.test` via the compose alias |
| Compile toolchain | `erlang` build stage | Release Erlang inside the base image (`compile.sh`) | Verified (S2) |

**Key insight:** ejabberd already has the routing hooks; the only custom code is a filter that asks the roster, and everything else is admin-API calls driven by the web DB.

## Common Pitfalls

### Pitfall 1: Stock modules leave D-21 holes
**What goes wrong:** typing notifications, presence, IQs and post-directed-presence messages from non-friends reach the client (S5, stock run).
**Why:** `mod_block_strangers` filters only `#message{}`, treats empty-body messages and errors as allowed, and passes senders in the recipient's `pres_a` set [VERIFIED: 26.09 `mod_block_strangers.erl` `filter_packet/1`, `need_check/1`].
**How to avoid:** load `mod_local_friends_only` (verified code below).
**Warning signs:** smoke check for typing or directed presence fails.

### Pitfall 2: Flaky start from the stock unix ctl socket listener
**What goes wrong:** a fresh container dies at boot with `{failed_to_start_child, {"unix:../sockets/ctl_over_http.sock", ...}, {{badmatch, {error, enoent}}, [{ejabberd_listener, set_definitive_udsocket, 2, ...}]}}`; restarting the same container repeats it.
**Why:** the provisional socket file name is base64 of a term containing 8 bytes derived from the random Erlang cookie; base64 can contain `/`, which turns the name into a missing subdirectory [VERIFIED: 26.09 `ejabberd_listener.erl` `get_provisional_udsocket_path/1`; observed name `g2gCbQAAAAjyz1jE/B6PA20...`]. The cookie lives in `$HOME=/opt/ejabberd`, the anonymous volume, so the same container keeps failing.
**How to avoid:** do not include that listener; `ejabberdctl status` still works (S13).

### Pitfall 3: Friend-side subscription stanzas rewrite rosters
See contradiction 1. Smoke must include the `unsubscribe` / `unsubscribed` case.

### Pitfall 4: Admin-API roster quirks
- `get_roster` hides pending-only items; `process_rosteritems list` shows them (S9 output listed `carol` pending items invisible to `get_roster`).
- `process_rosteritems action=delete` deleted rows (list became `[]`) but `get_roster` still returned the item: the mod_roster cache is not invalidated. `delete_rosteritem` clears it immediately (`get_roster` → `[]`) [VERIFIED: probe].
- `add_rosteritem` accepts an account that does not exist (S4).

### Pitfall 5: MUC defaults
- `max_users` is 200 per room by default and at service level [VERIFIED: 26.09 `mod_muc.erl` `mod_options`; `get_room_options` returned `'max_users': '200'`]. PERF-02 allows 1000 participants: set `mod_muc: max_users: 1000` and `default_room_options: max_users: 1000` [ASSUMED: values accepted, not probed].
- `access_register` defaults to `all`: any user can reserve nicknames service-wide; set `nobody` (joins still work, verified).
- Stock `default_room_options: mam: true` must go with `mod_mam` off (D-30). Startup then warns "Module mod_mam is recommended for module mod_muc" — harmless.
- `create_room_with_opts` on an existing room → HTTP 400 "Room already exists"; treat as success.

### Pitfall 6: slixmpp 1.17 test-harness traps
- `msg["error"]["condition"]` returns `''` for `policy-violation`; check `str(msg["error"])` for `policy-violation` and the text [VERIFIED: probe].
- The generic `presence` event did not see MUC presences (xep_0045 handles them); negative checks gave a false pass. Register raw handlers: `Callback("all-presences", MatchXPath("{jabber:client}presence"), ...)` and the same for messages [VERIFIED: probe].
- `connect()` signature is `connect(host, port)` returning a Future; set `enable_direct_tls = False`, `enable_plaintext = False`, and assign `ssl_context` [VERIFIED: introspection + probe].

### Pitfall 7: Smoke runs hit the sign-up limiter
`ANONYMOUS_WRITE_LIMIT: int = 20` per `ANONYMOUS_WRITE_WINDOW_SECONDS: int = 900`, keyed `register|<ip>` [VERIFIED: backend/app/core/config.py:31-32; backend/app/services/auth.py:63-64 `enforce_limit(self.anonymous_limiter, f"register|{ip}", "Too many sign-up attempts")`]. The smoke container has one IP; with 3 users per run, more than 6 runs in 15 minutes fail with 429. Keep the user count minimal (one friend pair reused for the ban, one stranger) and print a clear message on 429. D-05 forbids a weakening setting.

### Pitfall 8: Per-username lockout (D-04)
Anyone who knows a username can keep that user's Jabber login blocked with 5 wrong passwords per 300 s, because extauth carries no client IP. Web sign-in is unaffected (separate key). Accept as decided; mention in README limits.

### Pitfall 9: Extauth script output
Anything printed to stdout corrupts the `{packet, 2}` framing; log only to stderr (shows in `docker logs`, S11). Split the command with `split(":", 3)` because the password may contain `:` (the command is `str:join(Args, ":")`).

### Pitfall 10: Default secret duplicated
The backend Settings default and the compose default for ejabberd's `XMPP_AUTH_SECRET` must be the same literal. `env_ignore_empty=True` [VERIFIED: backend/app/core/config.py:7] lets compose pass `${XMPP_AUTH_SECRET:-}` to the backend, but ejabberd needs the real value, so compose holds `${XMPP_AUTH_SECRET:-<default>}` for the ejabberd service.

### Pitfall 11: X-OAUTH2 advertised
`sasl_mechanisms/2` offers X-OAUTH2 whenever auth is not anonymous-only [VERIFIED: 26.09 `ejabberd_c2s.erl`]. D-01 requires that only PLAIN is offered, so `disable_sasl_mechanisms: ["X-OAUTH2"]` is a required config line, not optional. The option parses as a list of upper-cased binaries and is subtracted from the mechanism list (`Mechs -- DisabledMechs`) [VERIFIED: 26.09 `ejabberd_options.erl` `opt_type(disable_sasl_mechanisms)`, `ejabberd_c2s.erl`]; the running effect is not probed [ASSUMED]. The smoke checks that the stream features after STARTTLS list only PLAIN.

## Code Examples

All files below ran in the lab and passed every check in "Spike Results" unless a line says otherwise.

### Dockerfile (ejabberd build context)
```dockerfile
FROM ghcr.io/processone/ejabberd:26.09.1
USER root
RUN apk add --no-cache python3 openssl
COPY compile.sh mod_local_friends_only.erl /tmp/build/
RUN sh /tmp/build/compile.sh /tmp/build/mod_local_friends_only.erl /opt/ejabberd-26.09/lib/ejabberd-26.9.0/ebin && rm -r /tmp/build
COPY extauth.py /opt/xmpp/extauth.py
COPY ejabberd.yml /opt/xmpp/ejabberd.yml
COPY --chmod=755 entrypoint.sh /opt/xmpp/entrypoint.sh
ENV EJABBERD_CONFIG_PATH=/opt/xmpp/ejabberd.yml
USER ejabberd
ENTRYPOINT ["/sbin/tini", "--", "/opt/xmpp/entrypoint.sh"]
CMD ["foreground"]
```

### compile.sh
```sh
#!/bin/sh
set -e
R=/opt/ejabberd-26.09
E=$(echo $R/erts-*)
BOOT=$(echo $R/releases/*/start_clean.boot)
BINDIR=$E/bin ROOTDIR=$R EMU=beam PROGNAME=erl $E/bin/erlexec -boot "${BOOT%.boot}" -boot_var RELEASE_LIB $R/lib \
  -noshell -eval 'case compile:file("'"$1"'", [{outdir, "'"$2"'"}, report, warnings_as_errors]) of {ok, _} -> halt(0); _ -> halt(1) end.'
```

### entrypoint.sh (cert at first start)
```sh
#!/bin/sh
set -e
cert=/opt/ejabberd/database/tls/server.pem
if [ ! -s "$cert" ]; then
  mkdir -p "${cert%/*}"
  openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=$EJABBERD_MACRO_HOST" \
    -addext "subjectAltName=DNS:$EJABBERD_MACRO_HOST,DNS:conference.$EJABBERD_MACRO_HOST" \
    -keyout "$cert.key" -out "$cert.crt" 2>/dev/null
  cat "$cert.crt" "$cert.key" > "$cert" && rm "$cert.crt" "$cert.key" && chmod 600 "$cert"
fi
exec ejabberdctl "$@"
```
Add `openssl x509 -in ... -out tls/server.crt` (mode 644) so the smoke container and reviewers can trust the certificate without reading the key [ASSUMED: variant not run; the trust test used the cert block extracted from `server.pem`]. The D-36 switch fits here: map one env var (for example `XMPP_LOCAL_FRIENDS_ONLY`) to `EJABBERD_MACRO_*` values before `exec` [ASSUMED: mechanism verified in S12, mapping not run].

### extauth.py
```python
import json
import os
import struct
import sys
import urllib.error
import urllib.request

URL = os.environ["XMPP_AUTH_URL"]
SECRET = os.environ["XMPP_AUTH_SECRET"]
TIMEOUT = float(os.environ.get("XMPP_AUTH_TIMEOUT_SECONDS", "20"))
ASKED = {"auth": 2, "isuser": 0, "removeuser": 0}


def ask(op: str, user: str, password: str) -> bool:
    body = json.dumps({"op": op, "username": user, "password": password}).encode()
    request = urllib.request.Request(
        URL, data=body, headers={"Content-Type": "application/json", "X-Xmpp-Auth-Secret": SECRET}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.load(response)["result"] is True
    except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
        print(f"extauth: {op} failed: {error}", file=sys.stderr, flush=True)
        return False


def main() -> None:
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    while True:
        head = stdin.read(2)
        if len(head) < 2:
            return
        (length,) = struct.unpack(">H", head)
        op, user, _server, *rest = stdin.read(length).decode().split(":", 3)
        ok = op in ASKED and ask(op, user, rest[0] if rest else "")
        stdout.write(struct.pack(">HH", 2, int(ok)))
        stdout.flush()


main()
```

### mod_local_friends_only.erl
```erlang
-module(mod_local_friends_only).
-behaviour(gen_mod).

-export([start/2, stop/1, reload/3, depends/2, mod_options/1, mod_doc/0]).
-export([filter_packet/1, drop_sent_error/1, filter_offline/1, filter_subscription/2]).

-include_lib("xmpp/include/xmpp.hrl").

start(_Host, _Opts) ->
    {ok, [{hook, user_receive_packet, filter_packet, 30},
          {hook, user_send_packet, drop_sent_error, 30},
          {hook, offline_message_hook, filter_offline, 30},
          {hook, roster_in_subscription, filter_subscription, 30}]}.

stop(_Host) -> ok.
reload(_Host, _NewOpts, _OldOpts) -> ok.
depends(_Host, _Opts) -> [{mod_roster, hard}].
mod_options(_Host) -> [].
mod_doc() -> #{}.

filter_packet({Pkt, State} = Acc) when is_record(Pkt, message); is_record(Pkt, presence); is_record(Pkt, iq) ->
    case is_local_stranger(xmpp:get_from(Pkt), xmpp:get_to(Pkt)) of
        false -> Acc;
        true ->
            case xmpp:get_type(Pkt) of
                error -> {xmpp:set_els(strip(Pkt), [E || E <- [xmpp:get_error(Pkt)], E /= undefined]), State};
                _ -> refuse(Pkt), {stop, {drop, State}}
            end
    end;
filter_packet(Acc) -> Acc.

drop_sent_error({Pkt, State} = Acc) when is_record(Pkt, message); is_record(Pkt, presence); is_record(Pkt, iq) ->
    case xmpp:get_type(Pkt) == error andalso is_local_stranger(xmpp:get_from(Pkt), xmpp:get_to(Pkt)) of
        true -> {stop, {drop, State}};
        false -> Acc
    end;
drop_sent_error(Acc) -> Acc.

filter_offline({_Action, #message{from = From, to = To} = Msg} = Acc) ->
    case is_local_stranger(From, To) of
        true -> refuse(Msg), {stop, {drop, Msg}};
        false -> Acc
    end.

filter_subscription(_Acc, #presence{from = #jid{luser = U, lserver = S}, to = #jid{lserver = S}})
  when U /= <<>> ->
    {stop, false};
filter_subscription(Acc, _) -> Acc.

strip(#message{} = M) -> M#message{body = [], subject = [], thread = undefined};
strip(#presence{} = P) -> P#presence{status = [], show = undefined};
strip(Pkt) -> Pkt.

is_local_stranger(#jid{luser = U, lserver = S} = From, #jid{luser = ToU, lserver = S} = To)
  when U /= <<>>, U /= ToU ->
    not mod_roster:is_subscribed(From, To);
is_local_stranger(_, _) -> false.

refuse(#message{type = T} = Msg) when T /= error, T /= groupchat, T /= headline ->
    Err = xmpp:err_policy_violation(<<"Messages from strangers are rejected">>, xmpp:get_lang(Msg)),
    ejabberd_router:route_error(Msg, Err);
refuse(#iq{type = T} = IQ) when T == get; T == set ->
    ejabberd_router:route_error(IQ, xmpp:err_service_unavailable());
refuse(_) -> ok.
```
The `user_send_packet` hook and `drop_sent_error/1` were added after the lab run and are not probed [ASSUMED]. Without them a banned user can forge a `type=error` stanza whose `<error/>` carries its own `<text/>`: `process_presence_out` routes a client's `type=error` presence as is, `process_presence_in` accepts it without a privacy check, a presence to a bare JID reaches every resource [VERIFIED: 26.09 `ejabberd_c2s.erl`, `ejabberd_sm.erl` `do_route`], and the receive-side `error` branch keeps the `<error/>` child. The same works for a `type=error` message to a full JID learned while the two were friends. A receive-side filter cannot tell a forged error from a genuine bounce, so the module drops client-sent errors to a local stranger at the sender. Server bounces (`route_error`, including the D-20 `policy-violation`) never pass `user_send_packet`, so they still arrive. For D-36, give the module an `enabled` option or leave it out of server B's module list via a macro-driven config; the toggle is not probed [ASSUMED].

### ejabberd.yml (lab version)
```yaml
define_macro:
  AUTH_METHOD: external
  LOCAL_FRIENDS_ONLY: true

hosts:
  - HOST

loglevel: info
certfiles:
  - /opt/ejabberd/database/tls/server.pem

auth_method: AUTH_METHOD
auth_use_cache: false
extauth_program: "/usr/bin/python3 /opt/xmpp/extauth.py"
extauth_pool_size: 4

s2s_access: none

listen:
  -
    port: 5222
    ip: "::"
    module: ejabberd_c2s
    max_stanza_size: 262144
    shaper: c2s_shaper
    access: c2s
    starttls_required: true
  -
    port: 5281
    ip: "::"
    module: ejabberd_http
    request_handlers:
      /api: mod_http_api

acl:
  local:
    user_regexp: ""
  compose_network:
    ip:
      - 10.0.0.0/8
      - 172.16.0.0/12
      - 192.168.0.0/16

access_rules:
  c2s:
    allow: all
  roster_edit:
    deny: all
  nobody:
    deny: all

api_permissions:
  "console commands":
    from: ejabberd_ctl
    who: all
    what: "*"
  "backend":
    from: mod_http_api
    who:
      ip: [10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16]
    what:
      - add_rosteritem
      - delete_rosteritem
      - get_roster
      - process_rosteritems
      - kick_user
      - unregister
      - create_room_with_opts
      - destroy_room
      - change_room_option
      - get_room_options
      - set_room_affiliation
      - get_room_affiliations
      - muc_online_rooms
      - status

shaper:
  normal:
    rate: 3000
    burst_size: 20000

shaper_rules:
  max_user_sessions: 10
  max_user_offline_messages: 100
  c2s_shaper: normal

modules:
  mod_admin_extra: {}
  mod_block_strangers:
    allow_local_users: false
    drop: true
  mod_blocking: {}
  mod_caps: {}
  mod_carboncopy: {}
  mod_client_state: {}
  mod_disco: {}
  mod_http_api: {}
  mod_last: {}
  mod_local_friends_only: {}
  mod_muc:
    access_create: nobody
    access_persistent: nobody
    access_mam: nobody
    access_register: nobody
    default_room_options:
      allow_change_subj: false
      allowpm: none
      allow_private_messages_from_visitors: nobody
      allow_query_users: false
      allow_subscription: false
      allow_user_invites: false
      allow_visitor_nickchange: true
      allow_voice_requests: false
      anonymous: false
      mam: false
      members_by_default: true
      members_only: false
      moderated: false
      persistent: true
      public: true
      public_list: true
  mod_muc_admin: {}
  mod_offline:
    access_max_user_messages: max_user_offline_messages
  mod_ping: {}
  mod_privacy: {}
  mod_private: {}
  mod_roster:
    versioning: true
    access: roster_edit
  mod_stream_mgmt:
    resend_on_timeout: if_offline
  mod_vcard: {}
  mod_vcard_xupdate: {}
  mod_version:
    show_os: false
```
Additions not yet probed, to add with the planner's tasks: `mod_http_api: default_version: 3`; `disable_sasl_mechanisms: ["X-OAUTH2"]` (required by D-01, Pitfall 11); `mod_muc: max_users: 1000` and `default_room_options: max_users: 1000`; the D-19 `access` rule on `mod_block_strangers` (empty in Phase 9). The unused `compose_network` ACL can go. Removed relative to stock and verified absent without breaking login, roster, MUC or offline: `mod_register`, `mod_http_upload` and the 5443 listener, `mod_pubsub`, `mod_avatar`, `mod_proxy65`, `ejabberd_stun` and `mod_stun_disco`, `mod_mqtt` and its listener, `mod_push`, `mod_push_keepalive`, `mod_mam`, `mod_fail2ban`, `mod_bosh`/`/websocket`, web admin (1880, `/admin`), `mod_announce`, `mod_configure`, `mod_adhoc`, `mod_adhoc_api`, `mod_shared_roster`, the 5223 direct-TLS listener and the unix ctl listener. `s2s_access: none` denies both directions through `ejabberd_s2s:allow_host1/2` [VERIFIED: 26.09 source]; the lab had no s2s listener, so the refusal itself was not probed.

### Compose service (sketch, not run as compose)
```yaml
  ejabberd:
    build: ./xmpp/ejabberd
    restart: unless-stopped
    ports:
      - "${XMPP_PORT:-5222}:5222"
    networks:
      default:
        aliases: [a.chat.test]
    environment:
      EJABBERD_MACRO_HOST: a.chat.test
      XMPP_AUTH_URL: http://backend:8000/internal/xmpp/auth
      XMPP_AUTH_SECRET: ${XMPP_AUTH_SECRET:-<same literal as the Settings default>}
    volumes:
      - ejabberd-data:/opt/ejabberd/database
    depends_on:
      backend:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "ejabberdctl", "status"]
      interval: 5s
      timeout: 5s
      retries: 30
      start_period: 5s
```
The image's own healthcheck is `ejabberdctl status` every 60 s [VERIFIED: image inspect]; each run boots an Erlang VM, so keep the interval at a few seconds, not 1 s.

### slixmpp connect with pinned certificate (verified)
```python
c = slixmpp.ClientXMPP("bob@a.chat.test/trust", "pass-bob")
c.enable_direct_tls = False
c.enable_plaintext = False
c.ssl_context = ssl.create_default_context(cafile="/work/server.crt")
c.connect("a.chat.test", 5222)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `mod_muc_occupantid` separate | Incorporated into `mod_muc` | 26.02 (`mod_doc` note) | Nothing to load |
| `allow_private_messages` room option | `allowpm` (`anyone|participants|moderators|none`) | 23.04 era (`opts_to_binary` compat) | Use `allowpm: none` |
| `kick_user` returning an integer | v2 returns `"Kicked sessions: N"` | 24.06 | Parse nothing; status 200 is enough |
| Unix-socket `ctl_over_http` in stock config | Optional | 25.x+ | Remove it here (Pitfall 2) |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Compose copies anonymous volumes from the old container on recreate, hiding rebuilt files under `/opt/ejabberd` | Anti-Patterns | Low: design avoids the path anyway |
| A2 | `mod_http_api: default_version: 3` keeps every verified shape | Pattern 2 | Low: shapes were probed on "latest"; check once after adding |
| A3 | `max_users: 1000` accepted at service and room level | Pitfall 5 | Rooms cap at 200 occupants |
| A4 | `disable_sasl_mechanisms: ["X-OAUTH2"]` removes X-OAUTH2 from the stream features | Pitfall 11 | D-01 not met: X-OAUTH2 stays advertised; the smoke mechanism check fails |
| A5 | Writing a separate `server.crt` and the D-36 env mapping in the entrypoint work as sketched | Code Examples | Smoke trust setup needs another path |
| A6 | Module `enabled` option or macro-driven module list for D-36 | Code Examples | Server B would filter local users |
| A7 | Phase 7 accept/remove/ban services, Phase 2 room create (D-51), Phase 6 settings/ban/delete (D-14, D-16, D-33, D-36), Phase 8 deletion (D-38) expose after-commit steps where Phase 9 adds calls | Pattern 3 | Integration points move; calls stay the same |
| A8 | `app/policy.py` (Phase 2, S-06) gives a query for friend pairs without bans and for public rooms and room bans, usable in bulk by reconcile | Pattern 4 | Reconcile needs its own repository query, still derived from the same rules |
| A9 | Phase 7/2/6 REST endpoints let the smoke create a friendship, a public room and bans without a browser | Validation | Smoke needs another setup route |
| A10 | `httpx.MockTransport` available in httpx 0.29.0 | Standard Stack | Use `unittest.mock.patch` on `XmppClient.call` instead |
| A11 | Reviewer Jabber clients (Gajim, Profanity) accept a self-signed cert for `a.chat.test` when connecting to `localhost:5222` | D-33 | README steps need adjusting; UAT item covers it |

## Open Questions (RESOLVED)

1. **Where the D-36 switch lives (entrypoint mapping vs module option).**
   - What we know: env macros override file macros (S12); a module cannot be dropped by a boolean macro alone.
   - Recommendation: entrypoint maps one env var to `EJABBERD_MACRO_ROSTER_ACCESS`, `EJABBERD_MACRO_ALLOW_LOCAL_STRANGERS` and a module `enabled` option; probe in Wave 0 of the plan.
   RESOLVED: entrypoint mapping plus a module option (plan 04). Task 1 gives `mod_local_friends_only` an `enabled` option fed by the `LOCAL_FRIENDS_ONLY` macro; Task 2 makes `entrypoint.sh` map `XMPP_LOCAL_FRIENDS_ONLY` (compose default `true`) to `EJABBERD_MACRO_LOCAL_FRIENDS_ONLY`, `EJABBERD_MACRO_ALLOW_LOCAL_STRANGERS` and `EJABBERD_MACRO_ROSTER_ACCESS`, and refuse any value but `true` or `false`. Instead of a Wave 0 probe, plan 04 runs the smoke once with the switch off and records that a stranger check fails (K020).
2. **Reconcile cost at scale.**
   - What we know: two `process_rosteritems` calls cover all rosters; rooms need one call plus per-room `get_room_options`/`get_room_affiliations`.
   - Recommendation: fine for demo scale and PERF-03 sizing; batch per room only when the diff says so.
   RESOLVED: accepted at the planned batching (plan 09, threat T-09-41, low). Each pass makes two `process_rosteritems` listings, one `muc_online_rooms` call, one room-ban query and, per public room, one `get_room_options` and one `get_room_affiliations` read; public rooms are paged 500 at a time, and writes happen only for differences.
3. **Typing-notification refusal noise.** The module bounces `policy-violation` for every refused non-error message, chat states included. Acceptable per D-20; clients may show repeated errors while a stranger types. No action unless UAT objects.
   RESOLVED: kept as D-20 decides (plan 04, threat T-09-22, accepted): one `policy-violation` error per refused chat or normal message, chat states included. No plan changes this behaviour; UAT may raise it as a new issue.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker Engine | Build and run ejabberd, smoke | ✓ | 29.8.2 (arm64) | — |
| `ghcr.io/processone/ejabberd:26.09.1` | ejabberd service | ✓ (pulled) | 26.09.1 | — |
| Alpine `python3`, `openssl` (apk, build time) | extauth, cert | ✓ | 3.14.10 / apk current | — |
| slixmpp 1.17.0 (PyPI) | smoke image | ✓ | 1.17.0 | — |
| uv | xmpp package lock | ✓ host 0.11.21; image pin 0.13.10 | — | — |
| A desktop Jabber client (Gajim/Profanity) | UAT for criterion 1 | not checked | — | Smoke covers the protocol; UAT stays manual |

**Missing dependencies with no fallback:** none.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Backend | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (`backend/pyproject.toml`) |
| Integration | `docker compose run --rm xmpp-smoke` (slixmpp 1.17.0) against the running stack |
| Quick run | `cd backend && uv run pytest tests/test_api/test_xmpp_auth.py tests/test_services/test_xmpp_sync.py -x -q` |
| Full suite | `cd backend && uv run pytest -x -q && uv run ruff check . && uv run mypy app` |
| Phase gate | `docker compose up -d --build --wait`, `docker compose ps` shows ejabberd healthy, then `docker compose run --rm xmpp-smoke` exits 0 |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| XMPP-01 | endpoint: secret required; `auth` true/false; unknown and deleted user false; `isuser`; `removeuser`; rate limit after 5 failures; success clears; 503 refunds | api | `uv run pytest tests/test_api/test_xmpp_auth.py -x` | ❌ Wave 0 |
| XMPP-01 | wrong password refused, right accepted over STARTTLS; stream features after STARTTLS list only PLAIN (Pitfall 11) | smoke | `docker compose run --rm xmpp-smoke` | ❌ Wave 0 |
| XMPP-01 | reset kicks live sessions; failure logged, reset succeeds | service | `uv run pytest tests/test_services/test_auth.py -k kick -x` | ❌ Wave 0 |
| XMPP-01, XMPP-02, XMPP-03 | `XmppClient` request shapes; non-200 and `httpx.HTTPError` raise `XmppUnavailable` | unit (patched HTTP) | `uv run pytest tests/test_services/test_xmpp_client.py -x` | ❌ Wave 0 |
| XMPP-01 | account deletion (D-15) calls `unregister`, then `delete_rosteritem` for each other user's item found by `process_rosteritems`; `XmppUnavailable` logged, deletion succeeds | service (patched `XmppClient`) | `uv run pytest tests/test_services/test_account_deletion.py -k xmpp -x` | ❌ Phase 8 file, Phase 9 adds cases |
| XMPP-03 | D-23: rename and description change call `change_room_option`; private calls `destroy_room`, public again calls `create_room_with_opts`; failure logged, request succeeds | service (patched `XmppClient`) | `uv run pytest tests/test_services/test_room.py -k xmpp -x` | ❌ Phase 2/6 file, Phase 9 adds cases |
| XMPP-03 | D-23: room deletion calls `destroy_room` after commit; failure logged, deletion succeeds | service (patched `XmppClient`) | `uv run pytest tests/test_services/test_room_delete.py -k xmpp -x` | ❌ Phase 6 file, Phase 9 adds cases |
| XMPP-02 | friends see presence and exchange a message; offline friend message arrives at next login | smoke | same | ❌ |
| XMPP-03 | MUC exists for public room, client joins; room ban → outcast; client cannot create rooms | smoke + service (patched client) | smoke; `uv run pytest tests/test_services/test_xmpp_sync.py -x` | ❌ |
| XMPP-04 | non-friend message, typing, presence, subscribe, IQ, direct invite not delivered; a banned user's forged `type=error` presence (to the bare JID) and `type=error` message (to the full JID) do not reach the banner; directed presence opens nothing; after ban nothing either way; friend `unsubscribe` leaves rosters `both`; mediated invite refused; error text `policy-violation` "Messages from strangers are rejected" | smoke | same | ❌ |
| XMPP-04 | reconcile diff: adds missing, deletes extra local-vhost items, leaves other domains, uses `delete_rosteritem` | unit (patched client) | `uv run pytest tests/test_services/test_xmpp_sync.py -x` | ❌ |
| XMPP-10 | image builds, module loads, ejabberd healthy | smoke | `docker compose up -d --build --wait` | ❌ |
| XMPP-01 (UAT) | real desktop client logs in | manual | README steps | — |

Every smoke negative check waits a bounded time (2-3 s was enough in the lab) and uses raw stanza handlers (Pitfall 6). Mutation proof for K020: running the smoke against a config without `mod_local_friends_only` fails the typing, presence, IQ and directed-presence checks (shown in S5), and without the subscription hook fails the `unsubscribe` check (contradiction 1).

### Sampling Rate
- **Per task commit:** quick run command above.
- **Per wave merge:** full suite.
- **Phase gate:** full suite plus the smoke check green before `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `backend/tests/test_api/test_xmpp_auth.py` — XMPP-01 endpoint
- [ ] `backend/tests/test_services/test_auth.py` — password reset kicks live Jabber sessions (XMPP-01)
- [ ] `backend/tests/test_services/test_xmpp_client.py` — request shapes, `XmppUnavailable`
- [ ] `backend/tests/test_services/test_xmpp_sync.py` — reconcile diff, after-commit failure logging
- [ ] `xmpp/client/` package with smoke entry point and `pyproject.toml`/`uv.lock`
- [ ] Compose `xmpp-smoke` service under a profile, mounting the ejabberd volume read-only for `tls/server.crt`

## Security Domain

### Applicable ASVS Categories
| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | Same argon2 hashes via `verify_password`; SASL PLAIN only after STARTTLS (`starttls_required: true`); per-username failure limit; no credential cache (`auth_use_cache: false`) |
| V3 Session Management | yes | `kick_user` on reset, `unregister` on deletion; stream management cannot resume a kicked session |
| V4 Access Control | yes | Roster-derived filter in ejabberd; admin API limited by `api_permissions` to private source IPs and a command allow-list (S14); endpoint shared secret |
| V5 Input Validation | yes | Pydantic op enum, username lowercased and length-checked; script splits on at most 3 colons |
| V6 Cryptography | yes | Per-install RSA 2048 self-signed cert, key mode 600, never committed; no hand-rolled crypto |
| V9 Communications | yes | STARTTLS required on 5222; admin API and extauth HTTP are plaintext inside the compose network only (ports not published) |
| V14 Configuration | yes | Unpublished 5269/5281; stock web admin, BOSH, upload, MQTT, STUN removed; no admin ACL |

### Known Threat Patterns
| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Non-friend spam, typing, presence probing | Information disclosure / Spoofing | `mod_block_strangers` + `mod_local_friends_only` (S5) |
| Roster tampering through subscription stanzas | Tampering | `roster_in_subscription` stop for local senders (contradiction 1) |
| Admin API reachable from host | Elevation of privilege | Port not published; IP allow-list; command allow-list |
| Credential stuffing through Jabber to bypass web limiter | Spoofing | `xmpp|<username>` limiter in the backend |
| Lockout of a user's Jabber login by others | Denial of service | Accepted (D-04); README note |
| Stock shared private key in image | Spoofing | Generate cert at first start (S8) |
| Default shared secret known | Elevation of privilege | Endpoint reachable only inside the compose network; override via env |

## Sources

### Primary (HIGH confidence)
- Throwaway-container probes against `ghcr.io/processone/ejabberd:26.09.1` (S1-S15), this session.
- ejabberd 26.09 source, tag `26.09` on github.com/processone/ejabberd: `extauth.erl`, `ejabberd_auth.erl`, `ejabberd_auth_external.erl`, `mod_block_strangers.erl`, `mod_roster.erl`, `mod_offline.erl`, `ejabberd_c2s.erl`, `mod_admin_extra.erl`, `mod_muc_admin.erl`, `mod_muc.erl`, `ejabberd_admin.erl`, `ejabberd_sm.erl`, `mod_http_api.erl`, `ejabberd_config.erl`, `ejabberd_listener.erl`, `ejabberd_s2s.erl`, `ejabberd_options.erl`.
- Repository files read this session: `backend/app/core/{config,security,rate_limit,lifespan}.py`, `backend/app/services/{auth,user,mail_client}.py`, `backend/app/repositories/user.py`, `backend/app/main.py`, `backend/pyproject.toml`, `backend/uv.lock`, `docker-compose.yml`, `frontend/nginx.conf`, `scripts/smoke.py`, rule file and skill.
- PyPI JSON API for slixmpp 1.17.0 and httpx 0.29.0.

### Secondary (MEDIUM confidence)
- 02, 06, 07, 08, 10 CONTEXT files for integration points (contracts, not code).

### Tertiary (LOW confidence)
- Compose anonymous-volume recreate behaviour (A1); untested config additions (A2-A6).

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — pulled, built and run.
- Architecture: HIGH for ejabberd side (probed), MEDIUM for backend wiring (depends on unbuilt phases).
- Pitfalls: HIGH — each reproduced or read in source.

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (image and slixmpp pinned; re-check only on an image bump)
