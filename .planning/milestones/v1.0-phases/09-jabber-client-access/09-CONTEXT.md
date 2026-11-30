# Phase 9: Jabber Client Access - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Phase 9 adds one Jabber server to the compose stack: ejabberd on the vhost `a.chat.test`. A user signs in from a standard Jabber client as `<username>@a.chat.test` with their web password, and a wrong password is refused (XMPP-01). Two Jabber users on the same server exchange one-to-one messages and see each other's presence (XMPP-02). A Jabber client joins the app's public rooms as multi-user chats (XMPP-03). A one-to-one Jabber message to a user who is not a friend, or between users where either side has banned the other, is not delivered (XMPP-04). The server is an ejabberd container, and the phase's Python XMPP code uses slixmpp (XMPP-10). The web app stays the only identity and policy authority. ejabberd asks it for passwords, and the backend writes rosters and rooms into ejabberd after each commit.

Not in this phase: the second server, federation and its TLS (XMPP-05, Phase 10); the rule for one-to-one messages from remote domains (S-62, Phase 10); the load test with 50+ clients per side and its bulk account command (XMPP-06, Phase 10); the site admin account, the connection dashboard and federation traffic statistics (XMPP-07 to XMPP-09, Phase 10); the web-to-Jabber bridge (XMPP-11, Phase 10); the README structure and the demo-data trigger (S-46, S-47, Phase 8; this phase only adds a Jabber section and relies on the shared user-creation service); the rest of v2 XMPP-14 ("Jabber clients get message archive, offline storage, message carbons, stream resumption and typing states"): message archive, and carbons, stream resumption and typing states as tested features. Offline storage is pulled forward (D-31), because requirements-v4.txt §5 says messages sent to offline users are persisted. Carbons and stream management stay on as stock modules (D-30) but are not tested; remote contacts and rooms across federation (XMPP-12, XMPP-13, v2); OMEMO, HTTP file upload, PubSub and Jingle (Out of Scope).

</domain>

<decisions>
## Implementation Decisions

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

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Scope and requirements
- `.planning/ROADMAP.md` — Phase 9 goal and its five success criteria; Phase 10 boundary
- `.planning/REQUIREMENTS.md` — XMPP-01 to XMPP-04, XMPP-10; v2 XMPP-12 to XMPP-14; Out of Scope (OMEMO, HTTP upload, PubSub, Jingle); interplay with AUTH-07, AUTH-08, AUTH-10, AUTH-12, SESS-02, SESS-04, DEPL-01
- `.planning/reference/requirements-v4.txt` §2.3.5 and §2.3.6 (ban and personal messaging rule), §5 (offline delivery, sign out scope), §6 (Jabber), §7 (`docker compose up` rule)
- `.planning/PROJECT.md` — Core Value and Key Decisions (ejabberd + slixmpp, Jabber obeys friend and ban rules, scope ladder)
- `.planning/STATE.md` — Phase 9 spike points

### Prior decisions
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — D-07 lowercase username, D-10 reserved names, server-side sessions

### Decisions of other phases
- `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` — room name and description rules (D-09, D-10), catalog contents and ban refusal (D-13 to D-16), Sessions-screen logout (D-07, D-39, D-40)
- `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` — read-only dialog rule (D-23 to D-26), ban scope, presence audience and unban (D-14, D-27 to D-37)
- `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` — account deletion and retired usernames (D-01 to D-14), demo data (D-15 to D-19), README layout (D-28 to D-31)
- `.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md` — server B topology (D-01 to D-04), remote-domain sender rule (D-05 to D-08), MAM statistics source (D-13 to D-16), bridge gateway `gw.a.chat.test` (D-24 to D-31)

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — outbound clients, after-commit failures, Settings, `app/policy.py`, tests
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — templates for the internal endpoint, admin API client, settings, lifespan worker and tests
- `AGENTS.md` — K035 data ownership, K010 reuse
- `.claude/CLAUDE.md` — pinned versions, Jabber J1 to J4, federation topology, auth bridge, research flags

### Research
- `.planning/research/STACK.md` — ejabberd auth methods, extauth plan, admin API commands
- `.planning/research/ARCHITECTURE.md` — Jabber (XMPP) Architecture, Topology, Recommended Project Structure, Internal Boundaries, Anti-Patterns 4 and 10
- `.planning/research/PITFALLS.md` — Pitfalls 1, 10, 15, 16, 17
- `.planning/research/FEATURES.md` — Jabber ladder (roster as friend list, MUC affiliations)
- `.planning/research/SUMMARY.md` — Jabber phase deliverables and open questions

### Code
- `backend/app/core/security.py` — `verify_password`, `run_in_slot` hash pool
- `backend/app/core/rate_limit.py` — `RateLimiter` for D-04
- `backend/app/core/config.py` — Settings, login failure limits, hash pool sizes
- `backend/app/services/auth.py` — login limiter, registration, `confirm_password_reset` (D-14 hook)
- `backend/app/services/user.py` — `change_password` (keeps Jabber sessions)
- `backend/app/services/mail_client.py` — pattern for the ejabberd admin API client
- `backend/app/repositories/user.py` — user lookups (username lookup to add)
- `backend/app/core/lifespan.py` — where the D-22 reconcile task starts
- `docker-compose.yml` — healthcheck and depends_on pattern
- `frontend/nginx.conf` — proxies only `/api/` and `/mailpit/`
- `scripts/smoke.py` — documented-check pattern for D-34
- `backend/Dockerfile` — uv and base image pattern for D-35

### External
- https://docs.ejabberd.im/developer/guide/ — extauth protocol
- https://docs.ejabberd.im/admin/configuration/authentication/ — external auth, caching
- https://docs.ejabberd.im/admin/configuration/modules/ — `mod_roster` access, `mod_block_strangers`, `mod_muc`, `mod_offline`, `mod_fail2ban`
- https://docs.ejabberd.im/developer/ejabberd-api/admin-api/ — roster, kick, room and affiliation commands
- https://raw.githubusercontent.com/processone/ejabberd/master/CONTAINER.md — image paths, UID 9000, macros

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/app/core/security.py` `verify_password`: argon2 check in the bounded pool, used as is by the D-01 endpoint.
- `backend/app/core/rate_limit.py` `RateLimiter` and `enforce_limit` in `services/auth.py`: one more limiter instance for D-04.
- `backend/app/services/mail_client.py`: template for the async ejabberd admin API client with a domain exception.
- `backend/app/core/config.py` Settings: existing `LOGIN_FAILURE_*` and `PASSWORD_HASH_CONCURRENCY` values are reused; new XMPP fields join them.
- `backend/app/schemas/user.py` `RESERVED_USERNAMES` and the username CHECK: localparts are already JID-safe.
- `scripts/smoke.py`: run-stamped users, `expect` and `require` helpers, exit on first failure.
- `.gitattributes` already forces LF line endings, so the extauth script runs on clones made on Windows.

### Established Patterns
- Layers: endpoint, service, repository; the service commits once, then publishes or syncs; a failure after commit is logged.
- Every access decision lives in `app/policy.py` (Phase 2); Jabber sync derives its rows from it.
- One uvicorn worker with in-process state; no broker.
- Compose: services build from local Dockerfiles, use healthchecks and `depends_on: condition: service_healthy`; only `WEB_PORT` is published today; nginx proxies only `/api/` and `/mailpit/`.
- Backend image installs with `uv sync --locked --no-dev`, so dev-only tools are absent at runtime.

### Integration Points
- `docker-compose.yml`: new `ejabberd` service, a named volume, `XMPP_PORT`, and the profiled `xmpp-smoke` service.
- Backend: an internal extauth endpoint outside `/api`, a username lookup in `backend/app/repositories/user.py`, XMPP Settings fields.
- `backend/app/services/auth.py` `confirm_password_reset`: Jabber kick after commit (D-14).
- Phase 7 friend and ban services: roster push after commit (D-22).
- Phase 2 and Phase 6 room services (create, rename, description, visibility, ban, unban, delete): MUC sync after commit (D-23, D-27).
- Phase 8 account deletion: kick and ejabberd cleanup (D-14, D-15).
- `backend/app/core/lifespan.py`: the non-blocking reconcile task (D-22).

</code_context>

<specifics>
## Specific Ideas

- Success criterion 4 wording: "A personal message sent from a Jabber client to a user who is not a friend, or who has banned the sender, is not delivered".
- XMPP-03 wording: "Public rooms can be joined from a Jabber client as multi-user chats".
- Addresses: `<username>@a.chat.test`; rooms `room-<chat_id>@conference.a.chat.test`.
- Refusal text from ejabberd: "Messages from strangers are rejected" (`policy-violation`).
- Numbers: port 5222 (`XMPP_PORT`); `extauth_pool_size` 4; hash queue 64; Jabber failure limit 5 in 300 s; reconcile every 5 minutes; 100-login burst queues inside ejabberd.
- Commands: `docker compose up` starts ejabberd; `docker compose run --rm xmpp-smoke` runs the check; `docker compose ps` shows Jabber health.
- Fallback hosts line, for clients with no host override only: `127.0.0.1 a.chat.test conference.a.chat.test`.
- Versions: `ghcr.io/processone/ejabberd:26.09.1`, slixmpp 1.17.0, `python:3.13-slim-trixie`.

</specifics>

<deferred>
## Deferred Ideas

- Message archive (MAM), stream resumption, typing states and tested carbons for Jabber clients: v2 XMPP-14. Phase 10 switches on `mod_mam` on server A for its traffic statistics (S-56, 10-CONTEXT D-13, D-16), so clients there get their own archive as a side effect.
- Private rooms and invitations as members-only MUCs: XMPP-03 names public rooms only.
- Web users adding users of another server (v2 XMPP-12) and rooms across federation (v2 XMPP-13).
- Bridging room messages between web and MUC: Phase 10 bridge decides (S-57).
- Browser Jabber access over WebSocket or BOSH: not asked for.
- A trusted local CA so clients show no certificate warning: only if reviewers report trouble.
- Jabber presence shown on the web and web presence shown in Jabber: Phase 10 bridge, if built.

</deferred>

---

*Phase: 9-Jabber Client Access*
*Context gathered: 2026-11-27*
