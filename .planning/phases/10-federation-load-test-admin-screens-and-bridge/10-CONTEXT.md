# Phase 10: Federation, Load Test, Admin Screens and Bridge - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning. Before execution, the user confirms D-05 and D-16: D-05 narrows a PROJECT.md Key Decision for remote senders and D-16 delivers part of v2 XMPP-14 early.
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Phase 9 delivers server A (`a.chat.test`). This phase adds a second Jabber server B (`b.chat.test`) that federates with A, so a user on A and a user on B exchange one-to-one messages both ways (XMPP-05). One documented command connects 50 clients to each server, sends messages A to B and back, and reports how many arrived and how fast (XMPP-06). A site admin account exists from first start, created from environment variables with documented defaults (XMPP-07). Only that admin opens two Jabber screens: a connection dashboard of connected Jabber clients and server-to-server links (XMPP-08), and federation traffic statistics from real measurements (XMPP-09). Last, a web-to-Jabber bridge for personal dialogs is attempted inside a half-day time box. If it is dropped, the README states the supported Jabber level (XMPP-11).

Not in this phase: Jabber login, local one-to-one messaging, presence, public rooms as MUC and local friend and ban enforcement (Phase 9). Server A's compose integration, its start rule and the ejabberd auth mechanism (Phase 9). The top menu itself and the classic look (Phase 2). The README skeleton, demo data and the account deletion flow (Phase 8). Web users adding a contact on another server, rooms across federation, and client archive, carbons, stream resumption and typing states (v2: XMPP-12, XMPP-13, XMPP-14). Offline storage ships in Phase 9 (`09-CONTEXT.md` D-31).

</domain>

<decisions>
## Implementation Decisions

### Server B and how a reviewer reaches it
- **D-01:** Server B is one ejabberd container for `b.chat.test` with internal auth and its own accounts. It has no backend, database or web app of its own. Its data lives on its own named volume, so accounts survive restarts. It starts under the same rule as server A: plain `docker compose up`, with no profile (`09-CONTEXT.md` D-06). It runs Phase 9's derived ejabberd image with internal auth (`09-CONTEXT.md` D-08). B has no web app, so no friends-only rule applies between B's own users: B runs with Phase 9's local friends-only switch off (`09-CONTEXT.md` D-36). [XMPP-05, XMPP-06] [S-55] (advisor's reading; confirm if wrong: with B-lite a B user can never be a web friend of an A user, so A-to-B messaging needs the remote-domain exemption in D-05; keeping friends-only literal across federation would need two ejabberds sharing one backend instead) — **Reversibility:** costly — switching to a shared-backend topology later needs a `users` home-domain column, a host check in Phase 9 auth and cross-site friend seeding.
- **D-02:** No account exists on B by default. B's in-band registration stays off. The README gives one command to create a B account by hand: `docker compose exec ejabberd-b ejabberdctl register <user> b.chat.test <password>`. The service is named `ejabberd-b`, next to server A's `ejabberd` (`09-CONTEXT.md` Integration Points). The load test creates its own B accounts (D-12). [XMPP-05, DEPL-05] [S-55]
- **D-03:** Server B's c2s port is published on the host at `${XMPP_B_C2S_PORT:-5223}` mapped to 5222. Server A keeps host port 5222 (S-48). Port 5269 stays inside the compose network on both. The README tells a reviewer to set host `localhost`, port 5223 and to accept the self-signed certificate in their Jabber client. [XMPP-05] [S-55]
- **D-04:** The connection dashboard and the statistics show server A only, the server this web app belongs to. B's 50 load-test clients show only in the load-test report. [XMPP-08, XMPP-09] [S-55]

### Who may send personal messages across federation
- **D-05:** Any user on the federated peer domain may send a one-to-one message to any local user, with no friendship needed. On A the peer is `b.chat.test`; on B it is `a.chat.test`. Local-to-local messages on A keep Phase 9's friends-only and ban rules unchanged. The README states this exemption under "Interpretations and known limits" and names XMPP-04 there. The user confirms it before execution; if refused, D-01 switches to two ejabberds sharing one backend. On confirmation, XMPP-04 in `.planning/REQUIREMENTS.md` is narrowed to senders on the local domain, with the peer-domain exemption written beside it, before this phase is verified, so a verifier checks the narrowed rule. [XMPP-05, XMPP-04, XMPP-06] [S-62] (advisor's reading; confirm if wrong: PROJECT.md says Jabber personal messages obey friends-only, and remote JIDs cannot be web friends, so the rule is relaxed for peer-domain senders; any peer user can write to a local user unasked) — **Reversibility:** costly — requiring roster consent instead adds subscription setup to the load test and to the reviewer's manual check.
- **D-06:** The rule is symmetric. A local user may message any JID on the peer domain. Each server opens and accepts server-to-server connections only with its peer domain; every other domain is refused in both directions. [XMPP-05, XMPP-06] [S-62]
- **D-07:** A local user stops one remote sender, or a whole remote domain, through their Jabber client's block list (XEP-0191). There is no web UI for it. [XMPP-05] [S-62]
- **D-08:** The peer domain is derived from the two vhost settings: A's peer is B's vhost and B's peer is A's vhost. There is no separate allowed-domains setting. [XMPP-05] [S-62]

### Load test command, scenario and report
- **D-09:** The one documented command is `docker compose run --rm loadtest`. The `loadtest` service sits under a `loadtest` profile, so plain `docker compose up` never starts it. It waits for both servers to be healthy. It also waits for the one-shot service `loadtest-accounts` in the same profile (`depends_on` with `condition: service_completed_successfully`). That service is built from the backend image, waits for the backend to be healthy and runs the D-12 account command. So `docker compose run --rm loadtest` stays the one command. The command's exit code is the test result. [XMPP-06]
- **D-10:** By default 50 clients connect to A and 50 to B. Client A[i] is paired with B[i]. Each pair sends 10 numbered messages each way, so 500 messages go A to B and 500 go B to A. Logins ramp at about 10 per second. Flags `--clients`, `--messages` and `--ramp` override the defaults. The report first prints the parameters it ran with. [XMPP-06]
- **D-11:** The report prints one block per direction (A to B, B to A): clients, logins ok and failed, sent, delivered, lost, and latency p50, p95, p99 and max. A message not received within 30 seconds counts as lost. The command exits non-zero on any failed login or lost message. There is no latency threshold and no results file. [XMPP-06]
- **D-12:** The command creates its accounts idempotently: `loadtest-a-001` to `loadtest-a-050` on A and `loadtest-b-001` to `loadtest-b-050` on B, all with one shared password from a setting with a default. An account that already exists, meaning a `users` row with that name, counts as success. The accounts are kept between runs and are not hidden from anything. On A, the `loadtest-accounts` service runs a backend CLI command that Phase 10 builds (`09-CONTEXT.md` D-05). It creates ordinary web users through the shared user-creation function (D-22), never through the IP-rate-limited public register route. On B, the load-test container registers its own accounts. Phase 8 retires a deleted username (`08-CONTEXT.md` D-11), so a load-test name whose account was deleted cannot be created again: the command names it and exits non-zero, and `docker compose down -v` resets the stack, as for the demo seed (`08-CONTEXT.md` D-16). [XMPP-06, DEPL-05]

### Federation traffic statistics
- **D-13:** The message counts come from server A's ejabberd message archive (mod_mam) stored in SQL on the compose Postgres. Archiving is on for every message (`default: always`) and clients cannot turn it off. The backend reads the archive read-only and keeps no copy of it. Phase 10 adds `mod_mam` with `db_type: sql` against the compose Postgres to server A's ejabberd config; all other ejabberd state stays in Mnesia as Phase 9 sets it. Rows are never pruned. Phase 10 adds archive removal (for example the `remove_mam_for_user` admin command, confirmed by research) to the Phase 9 account-deletion cleanup, so a deleted user's rows go with the account. "All time" therefore means since the volume was created, without deleted users' rows. [XMPP-09, XMPP-08] [S-56] (advisor's reading; confirm if wrong: it adds SQL storage for one ejabberd module and switches on a server-side archive that REQUIREMENTS defers for clients under XMPP-14) — **Reversibility:** costly — another source later means reworking A's ejabberd storage and the statistics query.
- **D-14:** The statistics tab shows one row per remote domain with "Messages in" and "Messages out", plus the server-wide counts of incoming and outgoing server-to-server connections. Direction is read from the sender address (`from`) of the stored stanza: a sender on the remote domain counts as in, a local sender as out. Only one-to-one chat messages count. A remote domain is any peer domain other than A's own vhost and its subdomains, so the bridge gateway and the MUC service never appear as remote. [XMPP-09] [S-56]
- **D-15:** Each count is shown for "All time", "Last hour" and "Last 5 minutes", computed from the stored archive rows, so the numbers survive a restart. [XMPP-09] [S-56]
- **D-16:** Jabber clients on A can fetch their own archive as a side effect, because no stock `mod_mam` option blocks client queries. This delivers the archive part of v2 XMPP-14 early. The README lists it under "Interpretations and known limits" and does not claim XMPP-14. The user confirms it before execution. [XMPP-09, XMPP-14] [S-56]

### Admin screens
- **D-17:** The top-menu item "Admin", placed before "Sign out" and shown only to the site admin, opens `/admin`. The page has two tabs: "Connection dashboard" and "Federation traffic info/statistics" (source §6 wording). [XMPP-08, XMPP-09]
- **D-18:** The connection dashboard shows "Connected clients (N)" and a table with the columns "JID", "Resource", "IP address", "Connection" (TLS or not) and "Connected for". A second block "Server-to-server links" lists one row per direction with the columns "Remote domain", "Direction" and "Connections". The counts come from `incoming_s2s_number` and `outgoing_s2s_number`. The remote domain is the peer domain, the only one D-06 lets connect, so the label is enforced by config, not guessed. If research finds an ejabberd 26.09 command that names the remote domain per link, the rows come from it instead. The screen is view-only. [XMPP-08] (the 26.09 admin API index lists only `incoming_s2s_number`, `outgoing_s2s_number` and `stop_s2s_connections` for s2s)
- **D-19:** Both tabs refresh every 5 seconds. When ejabberd cannot be reached, both admin endpoints answer 503, including the statistics endpoint, whose archive counts come from Postgres. The page shows the banner "Jabber server unavailable" over the last data it had. [XMPP-08, XMPP-09]
- **D-20:** Other users see no "Admin" item. Opening `/admin` directly shows "Not allowed". The admin API answers 403 to them. [XMPP-08, XMPP-09]

### Site admin seeding
- **D-21:** The site admin's credentials come from `ADMIN_EMAIL` (default `admin@chat.test`) and `ADMIN_PASSWORD` (default `admin12345`). The username is always `admin`. A new column `users.is_admin` defaults to false and is true only on this row. The admin is an ordinary web user, so `admin@a.chat.test` is also a Jabber login. [XMPP-07] — **Reversibility:** one-way — `users.is_admin` is a migration that the admin policy check and the `me` schema read.
- **D-22:** Each start creates the admin only if no user named `admin` exists. It never updates an existing row, so changing `ADMIN_*` after the first start has no effect; the README says these values apply to a fresh volume. If the email is already taken by another user, or the name `admin` is refused as retired (D-23), the start logs a warning, skips the seed and continues. The row is created through the shared user-creation function: the part of `AuthService.register` below the rate limiter, taking a plain username, email and password, which Phase 8's demo seed and the Phase 10 bulk command (D-12) also call. The reserved-name check stays in `UserCreate`, used only by the public route, so the seed passes `admin` straight to the shared function. Any Phase 9 Jabber account sync runs there too. [XMPP-07]
- **D-23:** The site admin may delete their own account like any user; this phase adds no special case to the deletion flow. Phase 8 retires a deleted username [S-45] (`08-CONTEXT.md` D-11), so the next start's seed is refused and skips (D-22), and that volume has no site admin until a fresh volume; the README says so. Under Phase 8's fallback, which frees the name, the next start recreates the admin. [XMPP-07, AUTH-10]

### Bridge identity and what crosses it
- **D-24:** The bridge is a slixmpp gateway component on `gw.a.chat.test`, run inside the backend process and connected to an ejabberd component listener. To a Jabber user, web user `alice` appears as the contact `alice@gw.a.chat.test`, next to her own login JID `alice@a.chat.test`. The README explains the two addresses. [XMPP-11, XMPP-10] [S-57] (advisor's reading; confirm if wrong: Jabber users see a second contact address per person instead of the login JID they already chat with) — **Reversibility:** costly — changing the identity later means rebuilding the bridge.
- **D-25:** Only personal dialogs are bridged. Web rooms are not bridged to MUC, and the README says room histories are separate. [XMPP-11, XMPP-03] [S-57]
- **D-26:** A Jabber message from `bob@a.chat.test` to `alice@gw.a.chat.test` becomes bob's message in the bob-alice personal dialog, through the same message-create path and policy as a web message. The sender must be a local web user on `a.chat.test`. Every new message in a personal dialog, written on the web or through the bridge, is sent to the other participant's login JID from `<author>@gw.a.chat.test`, never to the author. Loops cannot occur because the component never sends to its own domain. A gateway address is never in a roster (`09-CONTEXT.md` D-11), and gateway contacts get no roster items. So, only if the bridge ships, server A admits `gw.a.chat.test` as a sender in the `mod_block_strangers` `access` rule (`09-CONTEXT.md` D-19). The custom filter acts only on senders that are user accounts on the local vhost, so it never checks the gateway subdomain and needs no change (`09-CONTEXT.md` D-18). The bridge checks `app/policy.py` before it sends. [XMPP-11, XMPP-04] [S-57]
- **D-27:** Only text crosses the bridge. A web message with an attachment arrives on Jabber as its text plus "[attachment: <file name>]". Edits, deletes and replies are not propagated. [XMPP-11] [S-57]
- **D-28:** A Jabber message the web side refuses gets an XMPP error reply to the sender, and nothing is stored. Not friends or a ban either way gets `policy-violation` with the text "Messages from strangers are rejected", the same error as `09-CONTEXT.md` D-20. Text above 3072 UTF-8 bytes gets `not-acceptable`. A sender not on `a.chat.test` gets `service-unavailable`. [XMPP-11, MSG-01, XMPP-04] [S-57]

### Bridge time box and outcome
- **D-29:** The bridge gets half a day of work. It starts only after success criteria 1 to 4 pass. It opens with a go/no-go spike: the component connects and one personal message crosses each way. A failed spike ends the box early. [XMPP-11] [S-57]
- **D-30:** The bridge counts as shipped only when an automated end-to-end test passes both directions for a personal dialog (slixmpp client plus web API) and one policy refusal. One hand check with a real Jabber client goes into the verification notes. Anything less is a drop. [XMPP-11] [S-57]
- **D-31:** The bridge is built on its own branch, forked from the Phase 10 working branch. A drop means the bridge branch is never merged into it, so no bridge code, listener, subdomain, secret or setting reaches the Phase 10 deliverable. The README gets a support-level table (supported or not supported per Jabber feature) whatever the outcome; after a drop its row "Web and Jabber messages are bridged" reads "not supported". Offline storage is marked supported, because Phase 9 delivers it (`09-CONTEXT.md` D-31). [XMPP-11] [S-57]

### Carried forward (locked before this discussion)
- Site admin: a `users.is_admin` flag on a normal user row created at first start from environment variables with documented defaults; `admin` is reserved from self-registration; separate from room admins; other users are refused on admin screens; Phase 10 adds the column by migration. [S-54] (`.planning/REQUIREMENTS.md` XMPP-07, XMPP-08; `.planning/PROJECT.md` Key Decisions; `01-CONTEXT.md` D-10)
- `admin` is already refused at registration by `RESERVED_USERNAMES` in `backend/app/schemas/user.py`. `.test` email addresses are accepted. (`01-CONTEXT.md` D-09, D-10)
- The Jabber server is ejabberd 26.09.1 in a container; the load test and the bridge use slixmpp 1.17.0. (`.planning/PROJECT.md` Key Decisions; REQUIREMENTS XMPP-10)
- JID localpart is the immutable username with the web password; vhosts `a.chat.test` and `b.chat.test` with matching network aliases; c2s 5222 on the host for A; s2s 5269 internal. [S-48] (`.claude/CLAUDE.md` Federation topology)
- s2s TLS is optional and servers authenticate by dialback; `required_trusted` is not used; the `.test` TLD, never `.local`. (`.claude/CLAUDE.md` Federation topology in compose)
- Statistics never show fixed numbers. `mod_prometheus` is not planned around. `incoming_s2s_number` and `outgoing_s2s_number` count connections, not traffic. (REQUIREMENTS XMPP-09; `.planning/STATE.md` Blockers; `.claude/CLAUDE.md` Dashboard data)
- The browser never talks to the ejabberd admin API. The backend reads `mod_http_api` through a client class in `services/<target>_client.py` that raises a domain exception mapped to 503. (`.claude/rules/fastapi-service-architecture.md` Outbound calls, Errors)
- The site-admin check is one decision in `app/policy.py`; refused users get 403. Every bridge delivery decision is a policy function too. [S-06] (rule file Auth)
- Bridged personal messages follow can_post = friends and no ban either way; a frozen dialog refuses them. [S-40] (Phase 7; REQUIREMENTS XMPP-04)
- Bridge-injected messages use the same message-create path: seq under the chat row lock, published after commit. [S-02] (Phase 2)
- Message text is at most 3072 UTF-8 bytes, enforced by schema and `CHECK (octet_length(body) <= 3072)`. [S-08] (Phase 2)
- The bridge is the last, time-boxed item; a drop means the README states the supported level. (`.planning/ROADMAP.md` Phase 10 criterion 5; `.planning/STATE.md` Decisions)
- One uvicorn worker; no Redis or broker. Every host, port, domain, credential and timeout is a typed `Settings` field whose default works with no `.env`. (rule file Layers, Config)
- Where `.planning/research/` differs from the rule file, the rule file wins. (`.planning/PROJECT.md` Key Decisions)

### Aligned with phases discussed in parallel
- Phase 2 decided: the top menu reads "ChatLogo | Public Rooms | Private Rooms | Contacts | Sessions | Profile ▼ | Sign out", with routed pages in the centre column; a site-admin entry is a top-menu item "Admin" placed before Sign out, shown only to the site admin and added by Phase 10 [S-16] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-20 to D-22). This phase builds on it: D-17 adds the "Admin" item and the `/admin` page in the centre column, driven by `is_admin` on the `me` schema.
- Phase 2 decided: the look is dense and flat, with system sans-serif 14 px (13 px for timestamps and lists), white centre, light-grey side panels, 1 px gray-300 borders, one blue accent, square or rounded-sm buttons and no avatars, shadows, cards or bubbles; tokens are defined once in `frontend/src/index.css` with Tailwind v4 `@theme`, and Radix primitives use the same classes [S-22] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-23). This phase builds on it: the admin page reuses those tokens and Radix Tabs for its tabs, tables and the "Jabber server unavailable" banner, with no new visual conventions.
- Phase 2 decided: `messages.client_msg_id` is nullable; the REST send schema requires it, while messages the server creates without a browser, Phase 10 bridge messages included, store NULL and their events carry `client_msg_id: null` [S-02] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-46). This phase builds on it: the bridge's Jabber-to-web path calls the message-create service with no `client_msg_id` (D-26).
- Phase 8 decided: one root README with sections in this order: what it is; Quick start; Ports; Credentials; Demo data; Capacity check; Jabber; Interpretations and known limits. Ports lists only host-published ports with their override variable; Credentials is one table to which Phase 10 adds the site admin row with its env vars; Phase 10 adds the load-test command and the supported Jabber level to the Jabber section [S-46] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-28 to D-31). This phase builds on it: the site admin row with `ADMIN_EMAIL` and `ADMIN_PASSWORD` goes into Credentials, server B's port 5223 with `XMPP_B_C2S_PORT` into Ports, the load-test command, the B account command and the D-31 support-level table into Jabber, and the D-05 exemption and the D-16 archive into Interpretations and known limits.
- Phase 8 decided: demo data is created only by `docker compose exec backend python -m app.seed`, with no env flag; it creates alice, bob, carol, dave and eve (@chat.test, password demo-pass) through the shared user-creation code below the rate limiter, one public room "general" owned by carol with 10,500 bulk-inserted messages and a pending request from bob to alice, and no private rooms, dialogs, attachments or bans [S-47] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-15 to D-19). This phase builds on it: nothing from the demo data; the load-test accounts and the site admin use the same shared user-creation code but are not demo data.
- Phase 8 decided: a deleted username is retired and never registered again; a `usernames` registry row is inserted by the shared user-creation path and never deleted, and a taken or retired name answers 409 "Username already taken"; the email is free again at once; this is a reading that awaits the user's confirmation, with the fallback that frees the name [S-45] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-11, D-12). This phase builds on it: the admin seed skips a retired `admin` (D-22, D-23), and the idempotent load-test account command stops with a clear error on a retired load-test name (D-12).
- Phase 9 decided: ejabberd uses `auth_method: external`, a Python extauth script asking a backend endpoint outside `/api` behind a shared secret, which answers auth and isuser and refuses setpass and tryregister; credentials are not cached, the extauth pool size is 4 and failures are limited per username; every server-A account is a web user created through the shared user-creation service, and the load test creates its server-A accounts with a backend CLI command [S-49] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-01 to D-05). This phase builds on it: Phase 10 builds that CLI command over the shared user-creation service and the admin seed uses the same service (D-22). Phase 9 D-05 names the one-shot `loadtest-accounts` service of the backend image as the runner of that command, and `loadtest` waits on it, so XMPP-06 keeps one documented command (D-09, D-12).
- Phase 9 decided: ejabberd starts with plain `docker compose up` and has no profile; only the one-shot tools (xmpp-smoke, loadtest) sit behind profiles and run with `docker compose run --rm`; 5222 is published as `${XMPP_PORT:-5222}`, 5269 and the admin API stay internal, and the service is named `ejabberd` with the network alias a.chat.test; a derived image from ejabberd 26.09.1 takes vhost, auth method and secret from env; Mnesia data lives on a named volume, the service waits for the backend to be healthy and nothing depends on ejabberd [S-50] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-06 to D-10). This phase builds on it: server B (`ejabberd-b`) runs the same image with internal auth, its own volume and the same start rule (D-01, D-02); `loadtest` and `loadtest-accounts` sit in the `loadtest` profile, so plain `docker compose up` still has nothing that depends on either server (D-09). Phase 9 D-36 adds one environment switch for local friends-only enforcement, on for A; B runs with it off (D-01).
- Phase 9 decided: the Jabber roster is exactly the web friend list, pushed by the backend, and clients cannot edit it; a Jabber-only user shows offline on the web and a web-only friend shows offline in Jabber; a password reset or an account deletion kicks live Jabber connections, a password change and logout do not; deletion removes the user's ejabberd data; the Sessions screen lists web sessions only, and Jabber connections appear only on the Phase 10 dashboard [S-51] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-11 to D-17). This phase builds on it: the connection dashboard lists sessions from ejabberd `connected_users_info` (D-18), the bridge mirrors no presence and pushes no roster items (D-26), and D-13 adds archive removal to the deletion cleanup.
- Phase 9 decided: every web public room has one persistent, non-anonymous MUC `room-<chat_id>@conference.a.chat.test`, created and destroyed by the backend through the admin API and reconciled every 5 minutes; room bans become MUC outcasts; private rooms are never mirrored, Jabber users cannot create rooms, and web and MUC histories stay separate [S-52] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-22 to D-29). This phase builds on it: the bridge covers personal dialogs only and the README keeps room histories separate (D-25); the stable MUC address would allow room bridging later, but the half-day box (D-29) keeps rooms out; the MUC service never counts as a remote domain (D-14).
- Phase 9 decided: local Jabber friends-only and ban rules are enforced by the roster through `mod_block_strangers` (`allow_local_users: false`, `drop: true`) plus a custom roster-checking filter module that acts only on senders that are user accounts on the local vhost, so any other domain, a subdomain included, is governed only by the `access` rule; a refused sender gets `policy-violation` "Messages from strangers are rejected"; `s2s_access` denies all in Phase 9, and the `mod_block_strangers` `access` rule is the per-domain allowance point that Phase 10 opens [S-53] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-11, D-18 to D-22). This phase builds on it: D-05 and D-06 open `s2s_access` and the `access` rule to the peer domain only, local senders stay friends-only, `gw.a.chat.test` is admitted only if the bridge ships (D-26), and bridge policy refusals reuse the same error (D-28).

### Claude's Discretion
- The ejabberd mechanics for D-05 to D-08 (for example `mod_block_strangers` access with a server ACL, `s2s_access`, `EJABBERD_MACRO_*` env values, `mod_blocking`), to be verified in the federation spike with Docker DNS aliases and dialback.
- The module name of the backend account command, how the load-test container creates B accounts (for example B's admin API `register`), the shared password default, and raising ejabberd shaper or connection limits for the test if the spike shows throttling.
- How the backend reaches A's archive tables (database, schema, role), how the `from` address is extracted from the stored stanza, and the K029 plan check on the archive query; if the all-time count fails the plan check, research proposes the fix.
- Whether research finds an ejabberd 26.09 admin command that lists s2s links with their remote domain; if it does, D-18 takes its rows from it.
- Admin API paths, the admin policy function name, and query retry settings that make the banner appear at once.
- Component reconnect after an ejabberd restart, and what happens when the recipient has no Jabber session (follows A's offline-message config).
- How the README words the exemption in D-05, the two-address note in D-24 and the incidental archive in D-16.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and roadmap
- `.planning/reference/requirements-v4.txt` §6 — Jabber support, federation, load test ("50+ clients connected to one server - A, 50+ to another - B", "Messaging from A to B and back."), "Connection dashboard for admin", "Federation traffic info/statistics"; §3 performance targets
- `.planning/REQUIREMENTS.md` — XMPP-04 to XMPP-11, DEPL-04, DEPL-05, AUTH-10; v2 XMPP-12 to XMPP-14; Out of Scope table
- `.planning/ROADMAP.md` — Phase 10 goal and five success criteria; Phase 9 criteria this phase builds on
- `.planning/PROJECT.md` — Key Decisions (ejabberd plus slixmpp, Jabber scope with a time-boxed bridge, Jabber obeys friends and ban rules, site admin from env, demo data only by command, rule file wins)
- `.planning/STATE.md` — Phase 10 blockers: Docker DNS, dialback, self-signed s2s trust, no verified traffic source

### Earlier phase decisions
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — D-08 (password length), D-09 (`.test` emails), D-10 (`admin` reserved)
- `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` — D-20 to D-23 (top menu, "Admin" entry, classic look), D-46 (bridge messages store `client_msg_id` NULL), error statuses (403 when policy says no; the SPA signs out only on 401)

### Decisions of other phases
- `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` — D-11 (retired usernames), D-15 to D-19 (demo data command and the shared user-creation path), D-28 to D-31 (README sections, Ports and Credentials tables, where Phase 10 adds its rows)
- `.planning/phases/09-jabber-client-access/09-CONTEXT.md` — D-01 to D-05 (extauth, account path, the load-test bulk command), D-06 to D-10 (compose start rule, service `ejabberd`, derived image), D-11 to D-22 (roster as friend list, stranger filter, `access` rule for the peer domain, `policy-violation` refusal), D-23 to D-29 (MUC mapping), D-30 and D-31 (module set, offline storage), D-35 (slixmpp package and image), D-36 (local friends-only switch, off on server B), Reusable Assets (ejabberd admin API client)

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — Layers, Auth (`app/policy.py`), Config, Outbound calls, Errors (503), Query cost (K029), Tests and migrations
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — templates for the `is_admin` migration, admin endpoints, the ejabberd client, the lifespan seed and tests
- `AGENTS.md` — K011 (dropped bridge code), K029, K032, K035 (all writers of `users`, including the admin seed and load-test accounts)
- `.claude/CLAUDE.md` — pinned ejabberd 26.09.1, slixmpp 1.17.0, httpx; Jabber support levels J1 to J4; Federation topology in compose; Dashboard data; Research Flags

### Research
- `.planning/research/ARCHITECTURE.md` — Jabber (XMPP) Architecture: Level 1 table (dashboard, statistics, load test), Level 2 bridge candidates (gateway component), Topology: two servers (B-lite)
- `.planning/research/PITFALLS.md` — Pitfalls 16 (federation identity), 17 (compose federation DNS and TLS), 18 (load test measuring the wrong thing, login bursts), 19 (admin flag, 403, no fixed numbers)
- `.planning/research/STACK.md` — Federation topology, Dashboard data table, Stack Patterns by Variant (bridge)
- `.planning/research/FEATURES.md` — Jabber support ladder and federation features
- `.planning/research/SUMMARY.md` — research phases for federation, load test, admin screens and the bridge stretch

### External documentation
- https://docs.ejabberd.im/admin/configuration/modules/ — `mod_mam` (`default`, `access_preferences`), `mod_block_strangers`, `mod_blocking`
- https://docs.ejabberd.im/admin/configuration/toplevel/ — `s2s_access`, `s2s_use_starttls`
- https://docs.ejabberd.im/admin/configuration/listen/ — `ejabberd_service` component listener
- https://docs.ejabberd.im/developer/ejabberd-api/admin-api/ — `connected_users_info`, `incoming_s2s_number`, `outgoing_s2s_number`, `register`
- https://raw.githubusercontent.com/processone/ejabberd/master/CONTAINER.md — container ports, `ejabberdctl register`, `EJABBERD_MACRO_*`
- https://raw.githubusercontent.com/processone/ejabberd/master/sql/pg.new.sql — `archive` table and indexes
- https://slixmpp.readthedocs.io/en/latest/api/componentxmpp.html — `ComponentXMPP`
- https://docs.docker.com/compose/how-tos/profiles/ — a targeted profiled service starts without `--profile`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- The ejabberd admin API client that Phase 9 builds from the `backend/app/services/mail_client.py` pattern (`09-CONTEXT.md` Reusable Assets): Phase 10 adds the read commands `connected_users_info`, `incoming_s2s_number` and `outgoing_s2s_number` to it and reuses its URL and timeout Settings fields.
- `backend/app/api/dependencies.py` `current_user`: supplies the user; the admin service asks the `app/policy.py` site-admin function and answers 403.
- `backend/app/schemas/user.py` `RESERVED_USERNAMES`: already reserves `admin` and `xmpp`; `Email` normalizes the env email the same way as sign-in.
- `backend/app/repositories/user.py`: the write path for the admin seed and the A-side load-test accounts (K035).
- `backend/app/core/config.py` `Settings`: add `ADMIN_EMAIL`, `ADMIN_PASSWORD`, server B's vhost, the component secret and the load-test password as typed fields with compose-safe defaults. The ejabberd API URL and timeout are Phase 9's fields.
- `backend/app/core/lifespan.py`: empty lifespan, the place for the create-if-missing admin seed and the bridge component task; the entrypoint runs `alembic upgrade head` before it.
- `frontend/src/App.tsx` `RequireAuth` / `GuestOnly`: template for a `RequireAdmin` guard that renders "Not allowed".
- `backend/migrations/versions/0001` to `0003`: the next migration adds `users.is_admin` with server default false.

### Established Patterns
- Every env var is a typed `Settings` field; compose passes `${VAR:-}` with inline defaults, so `docker compose up` works with no `.env`.
- Endpoint, service, repository, model layers; the service commits once; `app/policy.py` is the only access authority; 403 for policy refusals, 503 for an unreachable outbound dependency.
- Only `web` publishes a host port today (`WEB_PORT` 8080); the Jabber c2s ports of A and B are deliberate exceptions.
- `depends_on` with `service_healthy` gates start order; the loadtest service uses the same gate on both ejabberd containers.
- `AuthService.register` validates through `UserCreate` (which refuses `admin`) and is IP rate-limited, so neither the admin seed nor bulk load-test accounts can call it as-is.

### Integration Points
- `docker-compose.yml`: server B (`ejabberd-b`), its host port 5223 and volume; the `loadtest` and `loadtest-accounts` services under the `loadtest` profile.
- `backend/app/models/user.py`, a new migration and the `me` read schema: `is_admin`.
- `backend/app/api/v1/api.py`: an admin router for connections and federation statistics.
- Phase 9's ejabberd config for A, which Phase 10 extends: `mod_mam` on SQL, the `mod_http_api` listener restricted to the compose network, the peer-domain rule, and (only if the bridge ships) the `gw.a.chat.test` component listener.
- Phase 2's message-create service and `app/policy.py`: the bridge's Jabber-to-web path calls them; the web-to-Jabber path runs after commit.
- Phase 2's top menu: the "Admin" item.

</code_context>

<specifics>
## Specific Ideas

- Source labels: "Connection dashboard for admin", "Federation traffic info/statistics"; scenario "50+ clients connected to one server - A, 50+ to another - B" and "Messaging from A to B and back."
- UI labels: menu item "Admin"; tabs "Connection dashboard" and "Federation traffic info/statistics"; "Connected clients (N)"; columns "JID", "Resource", "IP address", "Connection", "Connected for"; "Server-to-server links" with columns "Remote domain", "Direction", "Connections"; statistics columns "Messages in", "Messages out", windows "All time", "Last hour", "Last 5 minutes"; banner "Jabber server unavailable"; refusal page "Not allowed".
- Defaults: `ADMIN_EMAIL=admin@chat.test`, `ADMIN_PASSWORD=admin12345`, username `admin`; `XMPP_B_C2S_PORT=5223`.
- Load test: `docker compose run --rm loadtest`; 50 clients per side; 10 messages each way per pair (500 per direction); about 10 logins per second; 30-second loss timeout; accounts `loadtest-a-001` to `loadtest-a-050` and `loadtest-b-001` to `loadtest-b-050`; latency p50, p95, p99, max.
- B account command: `docker compose exec ejabberd-b ejabberdctl register <user> b.chat.test <password>`.
- Refresh every 5 seconds. Bridge time box: half a day. Bridge contact address `<username>@gw.a.chat.test`; attachment placeholder "[attachment: <file name>]"; error conditions `policy-violation` "Messages from strangers are rejected" (not friends or a ban), `not-acceptable` (over 3072 bytes) and `service-unavailable` (sender not on `a.chat.test`).
- README support-level row after a drop: "Web and Jabber messages are bridged" — not supported.

</specifics>

<deferred>
## Deferred Ideas

- Admin actions on the dashboard (kick a Jabber session, close a server-to-server link); the requirement asks only to list connections.
- Server B's clients on the dashboard, or a dashboard for B.
- The last load-test result (latency, delivery ratio) on the statistics screen; the command output carries it.
- A per-minute traffic chart or an export of statistics.
- Bridging public rooms to MUC; mirroring presence for gateway contacts.
- Web users adding a contact on another server and federated dialogs in the web UI (XMPP-12, v2).
- Users of another server joining rooms across federation (XMPP-13, v2).
- Client archive, carbons, stream resumption and typing states as supported features (XMPP-14, v2).
- More site admins or an admin-management screen.
- A web UI for the federation peer domain list; a third federating server or federation with public XMPP servers.

</deferred>

---

*Phase: 10-Federation, Load Test, Admin Screens and Bridge*
*Context gathered: 2026-11-27*
