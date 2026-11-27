# Phase 10: Federation, Load Test, Admin Screens and Bridge - Research

**Researched:** 2026-11-27
**Domain:** ejabberd 26.09.1 federation (s2s, dialback, access rules), slixmpp 1.17.0 load test and gateway component, mod_mam on PostgreSQL as a traffic source, FastAPI site-admin endpoints, React admin page
**Confidence:** HIGH for federation, access rules, archive format, admin API shapes, load-test behaviour and component mechanics (all probed live on ghcr.io/processone/ejabberd:26.09.1); MEDIUM for the bridge's message-create integration (depends on Phases 2 and 7, not built yet)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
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

### Deferred Ideas (OUT OF SCOPE)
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
</user_constraints>

### Decisions awaiting user confirmation

These are locked, but CONTEXT.md marks them "(advisor's reading; confirm if wrong: ...)" or its status line names them. The planner keeps them as written and gates execution on confirmation.

| Decision | What awaits confirmation | Evidence this research adds |
|----------|--------------------------|-----------------------------|
| D-01 | B-lite topology: B is a bare ejabberd with internal auth and no backend | Probe: a bare ejabberd B with internal auth federates with A both ways in about 0.3 s. Works as written. |
| D-05 | Peer-domain senders may message any local user with no friendship | Probe: with `mod_block_strangers` `access` admitting the peer domain, a B user's message reaches an A user who has no roster item for them, while a local stranger on A is still refused with "Messages from strangers are rejected". Works as written. |
| D-13 | `mod_mam` on SQL as the traffic source, archive always on, client prefs locked | Probe: tables are auto-created in Postgres, every 1:1 message is archived, a client's attempt to set `default='never'` is refused with `forbidden`. Works as written; see the D-14 consequence below. |
| D-16 | Clients on A can fetch their own archive (part of v2 XMPP-14) | Follows from D-13; stock `mod_mam` has no option that blocks client queries (option list read this session, quoted under Sources). |
| D-24 | The bridge contact is `<username>@gw.a.chat.test`, a second address per person | Probe: a slixmpp `ComponentXMPP` on `gw.a.chat.test` delivers to and receives from a local A user. Works as written. |

### Discretion items: recommendations

| Discretion item | Recommendation | Basis |
|-----------------|----------------|-------|
| ejabberd mechanics for D-05 to D-08 | `s2s_access: s2s` with `s2s: allow: peer` and ACL `peer: server: PEER`; `mod_block_strangers` `access: strangers_ok` with one list item per ACL; `PEER` set by `EJABBERD_MACRO_PEER` from the other server's vhost setting; `mod_blocking` + `mod_privacy` for XEP-0191 (Pattern 1) | Probe S1-S3c |
| Account command name, B accounts, shared password, shaper limits | `python -m app.loadtest_accounts` (name is free); B accounts via B's `mod_http_api` `register` (409 code 10090 = exists); password setting with a compose-safe default; stock shapers are enough (no throttling at 50+50, 10 logins/s) | Probe S6, S13 |
| How the backend reaches the archive | Same `chat` database and engine; one `text()` repository method; direction by `strpos(xml, ' from=''' \|\| bare_peer) > 0`; Alembic `include_name` filter | Probe S4, S7, S12 |
| A 26.09 command naming the remote domain per s2s link | None exists; D-18's config-derived label stands | 26.09 API index |
| Admin API paths, policy name, query retry | `GET /api/v1/admin/xmpp/connections` and `GET /api/v1/admin/xmpp/federation` under one `admin` router; `can_view_site_admin(user)` in `app/policy.py`; `refetchInterval: 5000`, `retry: false` (Pattern 7) | Rule file; TanStack docs |
| Component reconnect; recipient offline | `disconnected`/`connection_failed` handler reconnecting after a delay setting (Pattern 6). An offline recipient gets the gateway message from `mod_offline`: `mod_block_strangers`' `filter_offline_msg` runs the same `check_message`, which the `gateway` ACL passes | Probe S10; `mod_block_strangers.erl` (`filter_offline_msg({_Action, #message{} = Msg} = Acc) -> case check_message(Msg) of`) |
| README wording | D-05: "Any user on b.chat.test may send you a personal Jabber message; block them in your Jabber client." D-24: "In a Jabber client, web user alice appears as alice@gw.a.chat.test; her own Jabber login stays alice@a.chat.test." D-16: "Jabber clients on a.chat.test can fetch their own message archive; this is a side effect of the traffic statistics, not a supported feature." Plus Open Question 1's line | — |

## Locked Decisions Contradicted by Evidence

No locked decision fails as written. One consequence of D-13/D-14 needs the user's eyes, because it changes what "Messages out" means on the statistics screen:

- **Outgoing messages are archived at send time, before routing. Refused and undelivered messages count as "out".** In the probe, three messages from `alice@a.chat.test` to `eve@c.chat.test` were refused by A's own `s2s_access` (the sender got `forbidden` "Access denied by service policy"), yet all three are archive rows, so the statistics query returned a row `c.chat.test | in 0 | out 3`. The same holds for a message to B while B is down. Incoming rows are written only after the stranger filter passes: blocked incoming messages produced no rows. So "Messages in" = messages accepted on A from that domain; "Messages out" = messages A's users sent to that domain, delivered or not. D-14 still works as written ("Direction is read from the sender address"); the planner should not promise "delivered" on the screen. See Open Question 1 for the two options.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| XMPP-05 | Two servers started by docker compose federate: a user on server A and a user on server B can exchange messages in both directions | Spike S1-S3: Docker DNS aliases resolve `a.chat.test`/`b.chat.test`; s2s TLS with self-signed certs fails SASL EXTERNAL then falls back to dialback and succeeds; `s2s_access` with a `server` ACL admits only the peer and refuses a third domain both ways. Config in Pattern 1. |
| XMPP-06 | A load test, started by one documented command, connects 50+ clients to A and 50+ to B, sends A to B and back, and reports delivery and speed | Spike S6: prototype with 50+50 clients, 10 messages each way per pair, 10 logins/s: 100/100 logins, 1000/1000 delivered, p99 under 100 ms, no throttling with stock shapers. Spike S9: `docker compose run --rm loadtest` starts a profiled one-shot dependency without `--profile` and propagates exit codes. Pattern 5. |
| XMPP-07 | A site admin account is created at first start from environment variables, with documented default credentials | Existing code: `AuthService.register` is rate-limited (`backend/app/services/auth.py:63-65`: `async def register(self, db: AsyncSession, *, obj_in: UserCreate, ip: str | None) -> User:` / `enforce_limit(self.anonymous_limiter, f"register|{ip}", "Too many sign-up attempts")` / `hashed = await hash_password(obj_in.password)`) and `UserCreate` refuses reserved names (`backend/app/schemas/user.py:10-12, 24, 72-73`: `RESERVED_USERNAMES = frozenset(` … `"admin",` … `"xmpp",` … `if value in RESERVED_USERNAMES:` / `raise PydanticCustomError("username_reserved", "This username is reserved")`) [VERIFIED]. Seed goes through the shared creation function below the limiter (Phase 8). Pattern 3. |
| XMPP-08 | The site admin can open a connection dashboard listing connected Jabber clients and s2s links | Spike S5: exact JSON shapes of `connected_users_info`, `incoming_s2s_number`, `outgoing_s2s_number` on 26.09.1. No 26.09 command lists s2s links with their remote domain (full command index checked), so D-18's config-derived label stands. Pattern 4. |
| XMPP-09 | The site admin can view federation traffic statistics from real measurements | Spike S4/S7: archive table shape, stanza format (single-quoted attributes, `from` always present), one SQL statement that counts in/out per remote domain over three windows, measured at 1M rows. Pattern 2. |
| XMPP-11 | Web message reaches the Jabber client and a Jabber message appears on the web (time-boxed) | Spike S8/S10: component handshake, both directions, `mod_block_strangers` admits the gateway through an ACL, slixmpp does not auto-reconnect a component but a `disconnected` handler does. Pattern 6. |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

From `./CLAUDE.md` → `AGENTS.md`, `.claude/CLAUDE.md`, `~/.claude/CLAUDE.md` and `.claude/rules/fastapi-service-architecture.md` (the rule file wins over `.planning/research/`):

- **Layers:** endpoint → service → repository → model. Endpoints hold no queries or commits; services commit once and raise `HTTPException`; repositories hold every DB query (the archive aggregate included); `app/policy.py` is the only access authority (site-admin check and every bridge delivery decision).
- **Errors:** 403 when policy says no; 503 from the client wrapper when the XMPP admin API is unreachable; a failure after commit (bridge send, ejabberd cleanup) is logged, never fails the request; no bare `except Exception` returning success.
- **Config:** every env var is a typed `Settings` field with a default that lets `docker compose up` work with no `.env`; every host, port, domain, secret and timeout is a setting.
- **Outbound calls:** async client class in `app/services/<target>_client.py` (Phase 9's ejabberd admin client) raising a domain exception mapped to 503.
- **K029:** list/count/aggregate over a large table passes `EXPLAIN (ANALYZE, BUFFERS)`: no Seq Scan on a large table, estimates within 10×, no hash spill. `archive` is a large table (never pruned, D-13); the archive aggregate needs the user's explicit exception as a blocking checkpoint (Pitfall 5, Open Question 2).
- **K035:** the archive stays ejabberd's; the backend reads it read-only and stores no copy. All writers of `users` (admin seed, load-test accounts) go through the shared user-creation function.
- **K011:** a dropped bridge leaves no code, listener, subdomain, secret or setting behind (D-31 branch rule).
- **K006/K008/K016:** smallest working diff; no single-use helpers; no comments except a 1-2 line non-obvious "why"; migration files get a one-line title docstring only.
- **K012:** no imports inside functions (the ruff config already selects `PLC0415`).
- **K020:** each test must fail when its behaviour breaks.
- **K025:** no `# noqa`.
- **K026 / memory:** no `Co-Authored-By` or AI attribution in commits.
- **K032:** the dashboard and statistics endpoints return everything the screen renders in one response.
- **Tests:** `tests/` mirrors `app/`, savepoint `db` fixture on a throwaway Postgres container; patch outbound HTTP; never hit the compose DB.
- **One uvicorn worker; no Redis/broker.** The bridge component lives in the backend's event loop.
- **Stack pins:** ejabberd 26.09.1, slixmpp 1.17.0, httpx 0.29.0, Python 3.13, React 19 + TanStack Query 5.108.4, Radix (`radix-ui` 1.8.1), Tailwind 4.3.5, TypeScript 5.9.3.
- **Parallel-run rule for this research:** no repo edits besides this file; probes ran only as `research-p10-*` containers in the scratch directory, all removed.

## Summary

Every spike point listed in STATE.md for this phase was settled by a live probe on the pinned image (three ejabberd 26.09.1 containers, one Postgres 18, one slixmpp 1.17.0 client, on a private Docker network). Docker's embedded DNS resolves the vhost network aliases, so s2s needs no SRV records and no hosts entries. With the image's self-signed `server.pem`, each side first tries SASL EXTERNAL, fails on the self-signed certificate, retries with dialback and succeeds: `s2s_use_starttls: optional` plus `mod_s2s_dialback` is enough, and no CA or trust store work is needed. `s2s_access` pointing at an access rule that allows only a `server: PEER` ACL refuses a third server in both directions. A 50+50 client load test at 10 logins/s delivered 1000 of 1000 messages with p99 below 100 ms on stock shapers.

The traffic source works: `mod_mam` with `db_type: sql` makes ejabberd create `archive`, `archive_prefs` and `schema_version` in the configured database on first start (`update_sql_schema` defaults to true). Every 1:1 message is stored with `kind = 'chat'` (type `normal` included), and the stored XML always carries `from='…'` in single quotes, so direction is "from bare JID equals `bare_peer` → in". A single grouped statement with `strpos` computes all six counts per domain in about 115-200 ms at 1,000,000 rows; a regular-expression variant took 2.5 s and must not be used. Two traps were found and fixed in the probe: ejabberd's access-rule syntax `allow: [a, b]` means a AND b (use one list item per ACL), and Alembic's `check`/autogenerate tries to drop ejabberd's tables when they share the `chat` database (fixed with a verified `include_name` hook).

The admin API shapes are fixed by probe: `connected_users_info` returns `jid`, `resource`, `ip` (IPv4-mapped, `::ffff:172.22.0.6`), `connection` (`c2s_tls`), `uptime` seconds and more; the two s2s commands return bare integers. No 26.09 command lists s2s links by domain, so D-18's config-derived "Remote domain" label stands. For the bridge, a slixmpp `ComponentXMPP` on `gw.a.chat.test` sends as `alice@gw.a.chat.test` and receives messages addressed to it; `mod_block_strangers` admits it through a `server` ACL; slixmpp does not reconnect a component on its own, but a `disconnected`/`connection_failed` handler that calls `connect` again does.

**Primary recommendation:** Build federation, the load test, the admin seed and both admin screens on the probed configuration in Patterns 1-5 (one shared `ejabberd.yml` driven by `EJABBERD_MACRO_*` values, `mod_mam` SQL on A only, `strpos`-based statistics query, Alembic `include_name` filter), then run the bridge spike of D-29 using Pattern 6.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| s2s federation, peer-only admission, dialback | XMPP server (ejabberd A and B) | Compose network (DNS aliases) | Stock protocol edge; the app only supplies config values |
| Peer-domain sender exemption (D-05) and block list (D-07) | XMPP server A (`mod_block_strangers` `access`, `mod_blocking`) | — | Phase 9's custom filter acts only on local senders |
| Traffic measurement | XMPP server A (`mod_mam` → Postgres `archive`) | API / Backend (read-only aggregate) | ejabberd is the source of truth (K035); backend never copies |
| Connection dashboard data | XMPP server A (`mod_http_api`) | API / Backend (proxy, policy, 503 mapping) | Browser never talks to the admin API |
| Site-admin authorization | API / Backend (`app/policy.py`) | Browser (hide "Admin", "Not allowed" page) | UI hiding is cosmetic; 403 is the control |
| Site-admin seed | API / Backend (lifespan, shared user creation) | Database (`users.is_admin`, unique constraints) | Only writer path that bypasses the public route's `UserCreate` |
| Load-test accounts | API / Backend CLI (A side, shared creation) / XMPP server B admin API (B side) | Compose one-shot service | A accounts must be web users (Phase 9 D-05) |
| Load test driver | Load-test container (slixmpp) | — | Measures end-to-end latency in one process clock |
| Admin page, 5 s refresh, banner | Browser (React, TanStack Query) | — | Polling and last-data retention are client concerns |
| Bridge (if shipped) | API / Backend process (slixmpp component) | XMPP server A (`ejabberd_service` listener) | Must call the message-create service and policy in-process |

## Spike Results (probes run this session)

Probe stack: scratch `research-p10/compose.yml` (session scratchpad, not durable; load-bearing config and SQL are pasted in Patterns 1, 2 and 5; project `research-p10`, network `research-p10_default`, no published ports, containers `research-p10-{db,a,b,c,client}`, all removed with `docker compose down -v` at the end). One shared `ejabberd.yml` (`…/research-p10/ejabberd.yml`) with macros `HOST`, `PEER`, `MAM_DB`, `GW`, `GW_SECRET` set per container by `EJABBERD_MACRO_*` env. Server A: `a.chat.test`, peer `b.chat.test`, `MAM_DB=sql`. Server B: `b.chat.test`, peer `a.chat.test`, `MAM_DB=mnesia`. Server C (rogue): `c.chat.test`, peer `a.chat.test`. **Difference from the real stack:** A used internal auth (SCRAM) instead of Phase 9's extauth (PLAIN + argon2 through the backend). Federation, archive and admin API behaviour do not depend on the auth method; login cost does (see S6).

| # | Spike point | Result | Evidence (pasted output) |
|---|-------------|--------|--------------------------|
| S1 | Docker DNS for s2s | Network alias = vhost is enough; no SRV, no hosts file | `Outbound s2s connection started: a.chat.test -> b.chat.test` … `(172.22.0.4)` |
| S2 | Self-signed s2s trust | Not needed: EXTERNAL fails, dialback succeeds; first message delivered 0.32 s after send including s2s setup | `Failed outbound s2s EXTERNAL authentication a.chat.test -> b.chat.test (172.22.0.4): Authentication failed: Peer responded with error: self signed certificate (not-authorized)` / `Retrying with s2s dialback authentication` / `Accepted outbound s2s dialback authentication a.chat.test -> b.chat.test (172.22.0.4)`; client view: `carol inbox [(0.32, 'alice@a.chat.test/probe', 'a->b hello')]`, `alice inbox [(0.434, 'carol@b.chat.test/probe', 'b->a hello')]` |
| S3 | Peer-only s2s (D-06) | A refuses C outbound and inbound | Sender on A: `alice errors ['eve@c.chat.test forbidden Access denied by service policy']`; sender on C: `eve errors ['alice@a.chat.test remote-server-timeout Authentication failed: Peer responded with error: unrecognized error']`; A log: `Failed inbound s2s dialback authentication c.chat.test -> a.chat.test (::ffff:172.22.0.5): Verification failed: Access denied by service policy (forbidden)` |
| S3b | Peer exemption (D-05) and local friends-only intact | With the correct OR syntax, peer passes, local stranger refused. With `allow: [peer, gateway]` (AND) every peer message was refused | Wrong syntax: `carol errors ['alice@a.chat.test  Messages from strangers are rejected']`. Fixed: `alice inbox [(0.434, 'carol@b.chat.test/probe', 'b->a hello')]` and `dave errors ['alice@a.chat.test  Messages from strangers are rejected']` |
| S3c | XEP-0191 domain block (D-07) | Works for a whole remote domain | `alice inbox ['before block']` / `carol errors ['alice@a.chat.test service-unavailable ']` |
| S4 | MAM on Postgres | Tables auto-created at first start; only A opened SQL connections (B and C had the same `sql_*` options but no SQL module and opened none) | `Creating :pgsql table schema_version` / `Creating :pgsql table archive` / `Creating :pgsql table archive_prefs`; `pg_stat_activity`: `172.22.0.3 (A) idle 10` |
| S4b | Client cannot turn archiving off (D-13) | `access_preferences: none` refuses, archiving continues | `prefs refused forbidden MAM preference modification denied by service policy`; row `alice | carol@b.chat.test | after prefs attempt` |
| S5 | Admin API shapes | See Pattern 4 | `A connected_users_info (200, [{'connection': 'c2s_tls', 'ip': '::ffff:172.22.0.6', 'jid': 'alice@a.chat.test/laptop', 'node': 'ejabberd@localhost', 'port': 34584, 'priority': 0, 'resource': 'laptop', 'status': 'available', 'statustext': '', 'uptime': 3}, …])`; `A incoming_s2s_number (200, 1)`; `A outgoing_s2s_number (200, 1)` |
| S6 | Load test 50+50, 10 msgs each way per pair, ramp 10/s | No throttling, no loss | `logins ok 100 failed 0 in 10.22 s` / `a->b sent 500 delivered 500 lost 0 p50 15 p95 59 p99 94 max 97 ms` / `b->a sent 500 delivered 500 lost 0 p50 14 p95 62 p99 97 max 102 ms` |
| S6b | Argon2 cost behind Phase 9 extauth | 47 ms per verify in the backend image; pool of 4 ≈ 80 verifies/s, above the ~5/s A-side login rate | `verify ms 46.6`, `hash ms 33.8`, hash `$argon2id$v=19$m=65536,t=3,p=4` |
| S7 | Statistics query cost (K029) | 1,001,019 rows (100k remote): `strpos` version 115-209 ms, regex version 2.5 s; an expression index did not help (index scan over 101k rows: 170 ms) | `Parallel Seq Scan on archive … rows=33671.33 loops=3`, `Batches: 1  Memory Usage: 49kB`, `Execution Time: 115.236 ms` (strpos) vs `Time: 2524.959 ms` (regex); with index: `Index Scan using i_probe_remote … rows=101011.00`, `Execution Time: 170.430 ms` |
| S8 | Gateway component both ways | Works; gateway admitted by ACL | `bob inbox [('alice@gw.a.chat.test', 'web->jabber via gw')] errors []` / `gw got [('bob@a.chat.test/phone', 'alice@gw.a.chat.test', 'chat', 'jabber->web via gw')]` / A log `Accepted external component handshake authentication for gw.a.chat.test` |
| S8b | Listener `hosts` keyed by a macro | Map keys are not macro-expanded; `@HOST@` is rejected in listener hosts | `Invalid value of option listen->4->hosts: Invalid domain: gw.@HOST@`; with key `GW`: `Domain gw.a.chat.test is unconfigured for external component`. Listener-level `password: GW_SECRET` works |
| S8c | B user to the gateway | Refused by B's own `s2s_access` (gw is not B's peer), so D-28's `service-unavailable` branch is unreachable end-to-end | `carol errors ['alice@gw.a.chat.test forbidden Access denied by service policy']` |
| S9 | `docker compose run --rm loadtest` with a profiled one-shot dependency | Dependency started without `--profile`; failing dependency stops the run with exit 1; main exit code propagates; plain `up` starts neither | `accounts-ran` / `loadtest-ran` / `exit=3`; failing: `service "accounts" didn't complete successfully: exit 1` / `exit=1` |
| S10 | Component reconnect after ejabberd restart | slixmpp does not reconnect a component by itself; a handler does in ~2 s | No handler: `0.0 session_start 1` / `5.6 down NoneType` / `final starts 1`. Handler: `5.7 down NoneType` / `7.8 session_start 2` |
| S11 | `remove_mam_for_user` (D-13 cleanup) | Removes the user's rows; answers 200 for an unknown user too, so it runs safely after the web row is gone | `200 b'"MAM archive removed"'` (twice); `count 14` → `count 0` |
| S12 | Alembic vs ejabberd tables in the `chat` DB | `alembic check` wants to drop `archive`, `archive_prefs`, `schema_version`; the `include_name` hook fixes it | `FAILED: New upgrade operations detected: [('remove_table', Table('archive_prefs', …` → patched: `No new upgrade operations detected.` |
| S13 | B account registration by API (D-12) and README command (D-02) | `register` returns 200, then 409 with code 10090 for an existing account; `ejabberdctl register` works inside the container | `register a 1 200 "User loadtest-a-001@a.chat.test successfully registered"`; `(409, '{"code":10090,"message":"User alice@a.chat.test already registered","status":"error"}')`; `User carol@b.chat.test successfully registered` |

## Standard Stack

### Core
| Library / image | Version | Purpose | Why Standard |
|-----------------|---------|---------|--------------|
| `ghcr.io/processone/ejabberd` | 26.09.1 (reports `ejabberd 26.9.0`, Erlang/OTP 28; arm64 native image pulled and run) | Servers A and B: c2s, s2s, dialback, MAM, admin API, component listener | Locked (PROJECT.md); every Phase 10 mechanism was probed on it [VERIFIED: probe S1-S13] |
| slixmpp | 1.17.0 (`requires_python >=3.11`, cp313 manylinux/musllinux aarch64+x86_64 wheels, uploaded 2026-07-08) | Load-test clients; bridge `ComponentXMPP` | Locked (XMPP-10); `connect(host, port)` signature confirmed: `(self, host: str | None = None, port: int | None = None) -> _asyncio.Future` [VERIFIED: PyPI JSON + import in container] |
| PostgreSQL | 18 (`postgres:18-alpine`, compose `db`) | Holds ejabberd A's `archive` next to app tables | Already in the stack; ejabberd creates its own tables [VERIFIED: probe S4] |
| `mod_mam` (stock) | 26.09 | Traffic source (D-13) | Only stock per-message record with peer and direction; `mod_prometheus` not planned around [VERIFIED: probe S4, S7] |
| httpx | 0.29.0 | Backend → ejabberd admin API (Phase 9 client) | Pinned in `.claude/CLAUDE.md`; Phase 9 moves it to runtime deps [ASSUMED: Phase 9 does this] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `radix-ui` | 1.8.1 | Tabs for the two admin tabs | Installed by Phase 2 (`frontend/package.json` has no Radix yet) [ASSUMED: Phase 2 D-23 installs it] |
| @tanstack/react-query | 5.108.4 (installed) | `refetchInterval: 5000`, last data kept on error | [CITED: tanstack.com/query/v5/docs/framework/react/reference/useQuery] |
| pydantic-settings | 2.16.3 (installed) | New Settings fields | Existing pattern (`backend/app/core/config.py:7` `env_ignore_empty=True`) |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Archive in the `chat` DB, public schema | Separate `ejabberd` database or a dedicated role with its own `search_path` | Isolates ejabberd from app tables, but the Postgres image creates extra databases only on a fresh volume, and 26.09 has no PostgreSQL schema option (only `sql_schema_multihost` and `update_sql_schema` exist in `ejabberd_options_doc`) [VERIFIED: strings of ejabberd_options_doc.beam]. Needs a migration that creates a role/DB with a secret. Recommended only if the security review rejects the shared credentials (Open Question 3). |
| `strpos(xml, ' from=''' || bare_peer) > 0` | `substring(xml from ' from=''([^'']*)''')` regex | Regex is 12-20× slower (2.5 s vs 0.12-0.2 s at 1M rows) [VERIFIED: probe S7] |
| Listener-level component `password` | `hosts: {gw.a.chat.test: {password: …}}` literal key | Literal key cannot vary per container; macro keys are not expanded [VERIFIED: probe S8b]. The listener exists only on A and only on the bridge branch, so listener-level password is equivalent |
| Load-test latency from one process clock | Timestamps in message bodies compared across containers | Same process removes clock skew; the prototype used `time.monotonic()` at send and receive [VERIFIED: probe S6] |

**Installation:** nothing new for the Phase 10 core. On the bridge branch only: add `slixmpp==1.17.0` to `backend/pyproject.toml` and `uv.lock` (the backend image is `python:3.13-slim-trixie`, which the cp313 manylinux wheel serves).

**Version verification:** `slixmpp` latest on PyPI is `1.17.0`; `httpx` latest is `0.29.0` (uploaded 2026-11-26) [VERIFIED: https://pypi.org/pypi/<pkg>/json, fetched 2026-11-27].

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| slixmpp 1.17.0 | PyPI | 1.17.0 published 2026-07-08; project long-lived (fork of SleekXMPP) | unknown (seam reports `unknown-downloads`) | PyPI JSON has no `project_urls` (seam reason `no-repository`); upstream is the poezio project [ASSUMED] | SUS | Flagged: already locked by PROJECT.md and Phase 9 D-35; planner adds a `checkpoint:human-verify` before adding it to `backend/pyproject.toml` on the bridge branch |
| httpx 0.29.0 | PyPI | 0.29.0 uploaded 2026-11-26 (one day old) | unknown | github.com/encode/httpx | SUS (`too-new`, `unknown-downloads`) | Flagged: already in `backend/uv.lock` as a dev dependency; Phase 9 owns moving it to runtime. Phase 10 adds no new httpx install |
| radix-ui 1.8.1 | npm | published 2026-10-12 | 27,274,611/wk | github.com/radix-ui/primitives | OK | Approved (installed by Phase 2) |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** slixmpp, httpx (both pre-locked by earlier decisions; checkpoint before any new install)

## Architecture Patterns

### System Architecture Diagram

```
 Jabber client (host)                     Jabber client (host)
   localhost:5222 (STARTTLS)                localhost:5223 -> 5222
        |                                        |
        v                                        v
 +------------------------+   s2s 5269   +----------------------+
 | ejabberd  a.chat.test  |<============>| ejabberd-b b.chat.test|
 | extauth -> backend     |  dialback,   | internal auth,        |
 | block_strangers access |  peer-only   | friends-only off      |
 |  (peer, [gw])          |  s2s_access  | own volume            |
 | mod_mam db_type: sql --+---+          +----------^-----------+
 | /api mod_http_api      |   |                     | /api register
 | [5347 gw component]    |   |                     |
 +---^--------------^-----+   |          +----------+-----------+
     |              |         v          | loadtest (profile)   |
     | admin API    |   +-----------+    | 50 A + 50 B clients, |
     | (httpx)      |   | Postgres  |    | pairs, report, exit  |
     |              |   | chat DB:  |    +----------^-----------+
     |   slixmpp    |   | app tables|               | waits for
     |   component  |   | + archive |    +----------+-----------+
     |   (bridge)   |   +-----^-----+    | loadtest-accounts    |
 +---+--------------+---+     |          | (backend image, CLI, |
 | backend (1 worker)   |-----+ read-only| shared user creation)|
 | lifespan: admin seed |  aggregate     +----------------------+
 | /api/v1/admin/xmpp/* |
 | policy: is_site_admin|
 +----------^-----------+
            | REST, cookie
 +----------+-----------+
 | SPA /admin: tabs,    |
 | 5 s polling, banner  |
 +----------------------+
```

Flow for XMPP-09: Jabber user on A sends to B → A archives the outgoing stanza in `archive` (username = sender) → s2s → B delivers. B user sends to A → A's stranger filter admits the peer → A archives the incoming stanza (username = recipient) → delivered. Admin page polls `GET /api/v1/admin/xmpp/federation` → backend asks ejabberd for s2s counts (503 if down) → backend runs one aggregate over `archive` → response.

### Recommended Project Structure (additions only)
```
backend/app/
├── api/v1/endpoints/admin.py      # 2 GET routes, Depends(current_user)
├── services/admin.py              # policy check, 503 mapping, assembles responses
├── services/<ejabberd>_client.py  # Phase 9 client + connected_users_info, s2s counts
├── repositories/xmpp_archive.py   # the one text() aggregate over archive
├── schemas/admin.py               # ConnectedClient, S2SLink, DomainTraffic, ...
├── <loadtest accounts CLI module> # python -m app.<name>; shared user creation
└── core/lifespan.py               # create-if-missing admin seed (+ bridge task on bridge branch)
backend/migrations/versions/<next>_add_users_is_admin.py
backend/migrations/env.py          # include_name filter (Pitfall 3)
<Phase 9 slixmpp package>/loadtest.py   # the load-test driver, reuses Phase 9 shared connect module
<Phase 9 ejabberd build dir>/ejabberd.yml  # peer ACL, s2s_access, mod_mam, access rule
frontend/src/pages/AdminPage.tsx (+ .test.tsx)
```

### Pattern 1: Peer-only federation and peer exemption in one env-driven config
**What:** One `ejabberd.yml` serves A and B; values differ through `EJABBERD_MACRO_*` env. Probed on 26.09.1.
**When to use:** Phase 9's derived image (D-08) gains these keys.
```yaml
# Source: probe config …/research-p10/ejabberd.yml, run on ghcr.io/processone/ejabberd:26.09.1
define_macro:
  HOST: a.chat.test
  PEER: b.chat.test

hosts:
  - HOST

s2s_use_starttls: optional
s2s_access: s2s

acl:
  peer:
    server: PEER
  gateway:               # bridge branch only
    server: GW

access_rules:
  s2s:
    allow: peer
  strangers_ok:          # one list item per ACL = OR; "allow: [peer, gateway]" would be AND
    - allow: peer
    - allow: gateway     # bridge branch only

modules:
  mod_block_strangers:   # A only (friends-only switch on); Phase 9 owns its other options
    access: strangers_ok
    allow_local_users: false
    drop: true
  mod_blocking: {}
  mod_privacy: {}
  mod_s2s_dialback: {}
  mod_s2s_bidi: {}
```
A-only fragment: `mod_mam` and the `sql_*` options load on server A only. B keeps `mod_mam` off as 09-CONTEXT D-30 sets it, and B gets no app database credentials (D-01: B has no database of its own). The probe ran these keys in the shared file with `MAM_DB=sql` on A and `mnesia` on B; that split is not the target.
```yaml
# Server A only; values as probed (S4, S4b)
sql_type: pgsql
sql_server: db
sql_port: 5432
sql_database: chat
sql_username: chat
sql_password: chat
modules:                 # merged into A's module list by the A-only mechanism below
  mod_mam:
    db_type: sql
    default: always
    access_preferences: none
```
How A alone gets the fragment is not probed [ASSUMED, A6]. Constraints from the ejabberd file-format doc: an included file cannot redefine options already set in the main file, and "Macros are processed after additional configuration files have been included", so the include path cannot come from an `EJABBERD_MACRO_*` value [CITED: docs.ejabberd.im/admin/configuration/file-format/]. Candidate: the Phase 9 entrypoint that maps the D-36 switch (09-RESEARCH Open Question 1) adds the include only on A, and the fragment wraps its keys in `append_host_config` for A's vhost, which the same doc allows in included files. Probe it in Wave 0 with the D-36 mapping.
Compose side (env values; Phase 9 names the build directory and the other env keys):
```yaml
  ejabberd-b:
    build: <Phase 9 ejabberd build dir>
    environment:
      EJABBERD_MACRO_HOST: b.chat.test
      EJABBERD_MACRO_PEER: a.chat.test
      # Phase 9 keys: auth method internal, friends-only switch off
    ports:
      - "${XMPP_B_C2S_PORT:-5223}:5222"
    volumes:
      - ejabberd-b-data:/opt/ejabberd/database
    networks:
      default:
        aliases: [b.chat.test]
    healthcheck:
      test: ["CMD-SHELL", "ejabberdctl status"]
      interval: 2s
      timeout: 5s
      retries: 60
    restart: unless-stopped
```
The image's own healthcheck runs `ejabberdctl status` every 60 s (`"Interval":60000000000` in `docker image inspect`) [VERIFIED]; override the interval, or `service_healthy` gates wait up to a minute.

### Pattern 2: Federation statistics in one aggregate (D-14, D-15)
**What:** One statement, scoped by `kind = 'chat'` and remote domain, six counts per domain.
```sql
-- Source: probe S7 (stats2.sql), timed on 1,001,019 rows
WITH remote AS (
  SELECT split_part(bare_peer, '@', 2) AS domain,
         strpos(xml, ' from=''' || bare_peer) > 0 AS incoming,
         "timestamp" AS ts
  FROM archive
  WHERE kind = 'chat'
    AND split_part(bare_peer, '@', 2) NOT IN ('', :vhost)
    AND split_part(bare_peer, '@', 2) NOT LIKE '%.' || :vhost
)
SELECT domain,
       count(*) FILTER (WHERE incoming) AS in_all,
       count(*) FILTER (WHERE NOT incoming) AS out_all,
       count(*) FILTER (WHERE incoming AND ts >= (extract(epoch FROM now()) - 3600) * 1000000) AS in_hour,
       count(*) FILTER (WHERE NOT incoming AND ts >= (extract(epoch FROM now()) - 3600) * 1000000) AS out_hour,
       count(*) FILTER (WHERE incoming AND ts >= (extract(epoch FROM now()) - 300) * 1000000) AS in_5m,
       count(*) FILTER (WHERE NOT incoming AND ts >= (extract(epoch FROM now()) - 300) * 1000000) AS out_5m
FROM remote GROUP BY domain ORDER BY domain;
```
Why it is correct, from the probed rows: every archive row belongs to a local user (`username`) and names the other party in `bare_peer`; the stored stanza is the original, e.g. incoming `<message xml:lang='en' to='alice@a.chat.test' from='carol@b.chat.test/desk' type='chat' id='…' xmlns='jabber:client'>` and outgoing `<message xml:lang='en' to='carol@b.chat.test' from='alice@a.chat.test/laptop' type='chat' …>`. So "` from='` + bare peer occurs" ⇔ the peer sent it. The probed result on real traffic: `b.chat.test | 504 | 507 | …`, `c.chat.test | 0 | 3 | …`; gateway rows (`bare_peer` `alice@gw.a.chat.test`) and local rows were excluded. `timestamp` is microseconds since the epoch (`1795801752148413` for 2026-11-27 17:49:12 UTC) [VERIFIED: probe rows]. `compress_xml` must stay at its default `false`, or `xml` is no longer searchable text [CITED: ejabberd 26.09 modules doc, mod_mam: "When enabled, new messages added to archives are compressed … The default value is `false`"].

Archive table as created by 26.09.1 on first start (from `\d archive` in the probe): columns `username text`, `timestamp bigint`, `peer text`, `bare_peer text`, `xml text`, `txt text`, `id bigint` (`nextval('archive_id_seq'::regclass)`), `kind text`, `nick text`, `origin_id text`, `created_at timestamp without time zone` (`now()`); indexes `i_archive_timestamp`, `i_archive_username_bare_peer`, `i_archive_username_origin_id`, `i_archive_username_peer`, `i_archive_username_timestamp`. This is the single-host schema (no `server_host` column), matching `/opt/ejabberd/sql/pg.sql:94-112` in the image [VERIFIED: probe S4]. Tests create this table from that DDL (Wave 0).

### Pattern 3: Site-admin seed in the lifespan (D-21 to D-23)
**What:** Create-if-missing, never update, never fail startup. Reuses the shared creation function that Phase 8 extracts from `AuthService.register` (the part below `enforce_limit` at `backend/app/services/auth.py:64`).
```python
# Shape only: names of the Phase 8 shared function and its error are [ASSUMED]
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    async with SessionLocal() as db:
        await user_service.ensure_site_admin(db)
    yield
```
`ensure_site_admin`: look up username `admin` (repository method); if found, return. Otherwise normalize `settings.ADMIN_EMAIL` with the `Email` type (`backend/app/schemas/user.py` `_normalize_email` via `Email = Annotated[str, AfterValidator(_normalize_email)]`), call the shared creation function with `username="admin"`, set `is_admin=True` in the same transaction, commit. Catch the duplicate/retired outcome (Phase 8 maps it to 409 "Username already taken" / "Email already registered"), log a warning naming which, and return. The lifespan currently only yields (`backend/app/core/lifespan.py:7-9`) [VERIFIED]. Do not run the seed in a background task: a failed seed must be visible in the logs before `/health` answers, and argon2 costs ~34 ms (probe S6b).

### Pattern 4: Admin API client calls and endpoint shapes (D-18, D-19)
Probed result shapes on 26.09.1:
- `POST /api/connected_users_info` `{}` → list of objects with keys `connection` (`"c2s_tls"`), `ip` (`"::ffff:172.22.0.6"`), `jid` (`"alice@a.chat.test/laptop"`), `node`, `port`, `priority`, `resource` (`"laptop"`), `status`, `statustext`, `uptime` (seconds, int) [VERIFIED: probe S5].
- `POST /api/incoming_s2s_number` `{}` → `1`; `POST /api/outgoing_s2s_number` `{}` → `1` (bare JSON integers) [VERIFIED: probe S5].
- No 26.09 command lists s2s connections with their domain: the s2s-tagged commands in the 26.09 API index are only `incoming_s2s_number`, `outgoing_s2s_number` and `stop_s2s_connections` [VERIFIED: grep of the 26.09 API reference (`api.md`) for `s2s` headings]. D-18's fallback applies: one row per direction, "Remote domain" = B's vhost setting.

Column mapping for D-18: "JID" ← `jid` without resource (or as-is), "Resource" ← `resource`, "IP address" ← `ip` with a leading `::ffff:` stripped, "Connection" ← "TLS" when `connection` contains `tls`, "Connected for" ← `uptime` formatted. Endpoint order for the statistics route: call the two s2s commands first; any `httpx` error → the client's domain exception → 503 (D-19), then run the archive aggregate.

### Pattern 5: Load-test driver (D-09 to D-12)
**What:** One asyncio process, pairs A[i]↔B[i], send map keyed by body, latency from `time.monotonic()`.
```python
# Source: prototype …/research-p10/scripts/loadtest_proto.py (probe S6: 1000/1000 delivered)
for a, b in zip(a_clients, b_clients):          # ramp: 2 logins per 0.2 s = 10/s
    tasks += [asyncio.create_task(a.start("a.chat.test", timeout=60)),
              asyncio.create_task(b.start("b.chat.test", timeout=60))]
    await asyncio.sleep(2 / args.ramp)
logins = await asyncio.gather(*tasks)
for n in range(args.messages):
    for i, (a, b) in enumerate(zip(a_clients, b_clients)):
        ka, kb = f"ab|{i}|{n}", f"ba|{i}|{n}"
        sent[ka] = sent[kb] = time.monotonic()
        a.send_message(mto=b.boundjid.bare, mbody=ka, mtype="chat")
        b.send_message(mto=a.boundjid.bare, mbody=kb, mtype="chat")
    await asyncio.sleep(0.1)
# receive handler: latency[direction].append(time.monotonic() - sent.pop(body))
# then wait until sent is empty or 30 s after the last send; delivered = latencies <= 30 s,
# lost = unreceived + latencies > 30 s (D-11 is per message)
```
The prototype (`deadline = time.monotonic() + 30` after the last send, every received message counted as delivered) does not apply D-11 per message: an early message received after more than 30 s counted as delivered. S6 is unaffected (max 102 ms). B accounts: `POST http://b.chat.test:5280/api/register {"user": "loadtest-b-001", "host": "b.chat.test", "password": …}`; treat 200 and 409 with `"code":10090` as success (probe S13). A accounts: the `loadtest-accounts` one-shot runs the backend CLI before `loadtest` starts (probe S9 proves the gate). Certificate: the client must accept the self-signed certificate (prototype: `ssl_context.check_hostname = False`, `verify_mode = ssl.CERT_NONE`; Phase 9 D-35's shared connect module owns this). Percentiles: nearest-rank over the sorted latencies; `statistics` from stdlib is enough.

### Pattern 6: Bridge gateway component (D-24 to D-31, bridge branch only)
```python
# Source: probe S8 + S10 (comp_probe.py, reconnect_probe.py)
class Gateway(slixmpp.ComponentXMPP):
    def __init__(self) -> None:
        super().__init__(settings.XMPP_GATEWAY_DOMAIN, settings.XMPP_GATEWAY_SECRET)
        self.add_event_handler("message", self.on_message)
        self.add_event_handler("disconnected", self.reconnect_later)
        self.add_event_handler("connection_failed", self.reconnect_later)

    def reconnect_later(self, _event) -> None:
        asyncio.get_running_loop().call_later(
            settings.XMPP_GATEWAY_RETRY_SECONDS,
            lambda: self.connect(settings.XMPP_HOST, settings.XMPP_GATEWAY_PORT),
        )

# web -> Jabber, after commit of a dialog message:
gateway.send_message(mto=f"{partner}@{vhost}", mfrom=f"{author}@{gw_domain}", mbody=text, mtype="chat")
```
Settings names in this sketch (`XMPP_GATEWAY_DOMAIN`, `XMPP_GATEWAY_SECRET`, `XMPP_GATEWAY_RETRY_SECONDS`, `XMPP_HOST`, `XMPP_GATEWAY_PORT`) are placeholders [ASSUMED]; Phase 9 names the host setting.

ejabberd side: an `ejabberd_service` listener on 5347 with `password: GW_SECRET` at listener level (probe S8b), not published, plus the `gateway` ACL in `strangers_ok`. Inbound: the `message` handler checks the sender's domain equals A's vhost, maps `to`'s localpart to the web user, opens `async with SessionLocal() as db:` and calls the Phase 7 dialog message-create service (`client_msg_id=None`, Phase 2 D-46); refusals answer with an error stanza (`policy-violation` / `not-acceptable` / `service-unavailable`, D-28). Construct the component inside the running loop (lifespan), keep a reference to the task, and disconnect on shutdown.

### Pattern 7: Admin page polling (D-17, D-19, D-20)
```tsx
// Source: TanStack Query v5 useQuery reference (retry default 3 on the client; data = last successful data)
const query = useQuery({
  queryKey: ["admin", "connections"],
  queryFn: ...,
  refetchInterval: 5000,
  retry: false,
});
// query.data stays the last good payload; query.isError (or isRefetchError) shows "Jabber server unavailable"
```
`retry: false` makes the banner appear on the first failed poll instead of after three back-off retries [CITED: TanStack useQuery reference: retry "Defaults to `3` on the client"; `data` is "The last successfully resolved data for the query"; `isRefetchError` "Will be `true` if the query has an error and still has data to display"]. A 403 must not sign the user out: Phase 2 states the SPA signs out only on 401.

### Anti-Patterns to Avoid
- **`allow: [peer, gateway]` in an access rule:** ejabberd reads it as "peer AND gateway", which never matches; every peer message was refused in the probe. Use one list item per ACL.
- **Macro as a YAML map key or `@HOST@` in listener `hosts`:** not expanded / rejected (probe S8b).
- **Regex over `xml` in the statistics query:** 2.5 s at 1M rows vs 0.12-0.2 s for `strpos`.
- **Counting from `peer`:** outgoing rows store a bare `peer` (`carol@b.chat.test`) while incoming rows store the full JID (`carol@b.chat.test/desk`); it is not a direction signal.
- **Reading `archive` through an ORM model:** a model in `Base.metadata` would make Alembic own ejabberd's table (Pitfall 3). Use `text()` in a repository. This is an intentional deviation from the rule file's "Repositories subclass `BaseRepository[Model, CreateSchema, UpdateSchema]`": the repository has no model, so it cannot subclass it. The planner records the deviation and its reason in the plan (AGENTS.md K001).
- **Fixed numbers anywhere on the admin screens:** XMPP-09 and Pitfall 19.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Server-to-server auth between A and B | A private CA, cert generation, trust stores | Stock dialback (`mod_s2s_dialback`) with `s2s_use_starttls: optional` | Probe S2: works with the image's self-signed cert out of the box |
| Peer allow-list | Custom stanza filter for remote senders | `s2s_access` + `mod_block_strangers` `access` with a `server` ACL | Probe S3/S3b |
| Per-user remote block | Web UI or backend table | XEP-0191 via `mod_blocking` | Probe S3c, D-07 |
| Traffic counters | Counters in the backend, a hook module, log parsing | `mod_mam` SQL rows + one aggregate | Real per-message rows, survive restarts (D-15), no derived copy (K035) |
| Archive tables / schema | Alembic migration for `archive` | ejabberd `update_sql_schema` (default true) | Probe S4; ejabberd owns its schema |
| s2s link listing | Parsing `ejabberdctl` output or WebAdmin HTML | `incoming_s2s_number` / `outgoing_s2s_number` | Only API-backed source in 26.09 |
| B account creation | Shell into the container from the load test | B's `mod_http_api` `register` | Probe S13; idempotent via 409 code 10090 |
| Load-test start gating | Wait loops in the script | `depends_on` `service_healthy` / `service_completed_successfully` | Probe S9 |
| XMPP protocol in the bridge | Raw sockets / XEP-0114 handshake code | slixmpp `ComponentXMPP` | Probe S8 |
| Polling, stale-data retention | Own timers and state | TanStack Query `refetchInterval` | Cited above |

**Key insight:** every Phase 10 server-side capability is configuration of a stock ejabberd module plus one read-only SQL statement; the only new code paths are the admin seed, two read endpoints, the load-test driver and (time-boxed) the bridge.

## Common Pitfalls

### Pitfall 1: Access-rule list means AND
**What goes wrong:** `strangers_ok: allow: [peer, gateway]` never matches, so every peer and gateway message is refused with "Messages from strangers are rejected".
**Why it happens:** in ejabberd access rules a list under one action is a conjunction of ACL conditions.
**How to avoid:** one list item per alternative: `- allow: peer` / `- allow: gateway` (probe S3b, both forms run).
**Warning signs:** B users get `policy-violation` from A users who have no roster item for them.

### Pitfall 2: "Messages out" counts send attempts
**What goes wrong:** the statistics show traffic to a domain that never received it (probe: `c.chat.test | 0 | 3` after A refused all three).
**Why it happens:** `mod_mam` archives the sender's copy when the message leaves the sender's session, before s2s routing; incoming copies are archived only after the stranger filter.
**How to avoid:** state the meaning on the screen or README (Open Question 1). Do not try to reconcile with bounces.
**Warning signs:** a non-peer domain row with "Messages in" 0.

### Pitfall 3: Alembic wants to drop ejabberd's tables
**What goes wrong:** `alembic check` fails and `alembic revision --autogenerate` writes `drop_table('archive')`, `drop_table('archive_prefs')`, `drop_table('schema_version')` against the compose DB.
**Why it happens:** `backend/migrations/env.py:8` compares `Base.metadata` to every table in the database.
**How to avoid:** the `include_name` hook in Code Examples (probe S12: `No new upgrade operations detected.`). `tests/test_migrations.py` runs on a fresh database without ejabberd tables, so it does not catch this.
**Warning signs:** a generated migration that drops a table the app never defined.

### Pitfall 4: s2s "bouncing" right after a peer start
**What goes wrong:** messages to B fail for up to about a minute when A tried to reach B before B was ready.
**Why it happens:** after a failed outbound attempt ejabberd bounces traffic for a back-off period; probe log on C: `Failed to establish outbound s2s connection c.chat.test -> a.chat.test: authentication failed; bouncing for 54 seconds`.
**How to avoid:** `loadtest` waits for both servers `service_healthy`; ejabberd healthcheck interval 2 s (Pattern 1); README tells reviewers to wait until `docker compose ps` shows both healthy.
**Warning signs:** `remote-server-not-found` / `remote-server-timeout` errors in the first minute only.

### Pitfall 5: K029 on the all-time aggregate
**What goes wrong:** the plan check shows `Seq Scan on archive` for the "All time" counts.
**Why it happens:** the statement aggregates every remote row; no index avoids visiting them. Measured: expression index on `split_part(bare_peer,'@',2)` → index scan of 101,011 rows in 170 ms, worse than the parallel seq scan (115 ms). Row estimate vs actual per worker: 412,850 vs 33,671 (no join, so the 10× rule's join clause does not apply). `Batches: 1`, no spill.
**How to avoid:** use `strpos`, not a regex. `archive` is a K029 large table: the rule file defines large as "a table that grows without bound", and D-13 says "Rows are never pruned". So the plan check fails on `Seq Scan on archive`, and the plan must gate on the user's explicit K029 exception (Open Question 2). Not probed: a partial covering expression index for an Index Only Scan. PostgreSQL's planner uses an index-only scan only when "all _columns_ needed by the query are available from the index", even for expression indexes [CITED: postgresql.org/docs/18/indexes-index-only-scans.html], so an index on `split_part(bare_peer,'@',2)` and `strpos(xml, …)` would need `INCLUDE (bare_peer, xml)`, which copies every stanza into the index. The other scan-free design is a counter table, which K035 rejects without a verified need.
**Warning signs:** statistics endpoint above ~200 ms; archive above 1M rows.

### Pitfall 6: Component never reconnects by itself
**What goes wrong:** after an ejabberd restart the bridge stays offline until the backend restarts.
**How to avoid:** `disconnected` and `connection_failed` handlers that call `connect(host, port)` after a delay setting (probe S10).

### Pitfall 7: Image healthcheck interval is 60 s
**What goes wrong:** `depends_on: service_healthy` waits up to a minute per ejabberd.
**How to avoid:** override `healthcheck.interval` (2 s used in the probe; healthy within ~20 s of start).

### Pitfall 8: Config edits to a bind-mounted single file
**What goes wrong:** replacing a bind-mounted `ejabberd.yml` on the host (editors and `write` create a new inode) leaves the container with a missing file: `Failed to read YAML file '/opt/ejabberd/conf/ejabberd.yml': no such file or directory` on `reload_config`.
**How to avoid:** bake the config into the derived image (Phase 9 D-08 already does) and rebuild; restart picks up a bind mount again.

### Pitfall 9: The "IP address" column for host clients
**What goes wrong:** reviewers connecting through the published port see a Docker address, not their LAN IP. The probe (client inside the network) showed `::ffff:172.22.0.6`.
**How to avoid:** strip `::ffff:`, show as-is, and say in the README that the address is the one ejabberd sees (Phase 9 D-04 notes the same NAT effect). [ASSUMED: Docker Desktop shows its gateway address]

### Pitfall 10: Login bursts through extauth
**What goes wrong:** raising `--ramp` far above 10/s queues A-side logins behind 4 argon2 slots (Phase 9 D-03).
**How to avoid:** keep default 10/s (≈5/s on A); measured 47 ms per verify, so 4 slots handle ≈80/s. Report failed logins separately from lost messages (D-11).

### Pitfall 11: The bridge refusal branches that cannot be reached end-to-end
**What goes wrong:** an end-to-end test for D-28's `service-unavailable` (sender not on `a.chat.test`) cannot be written: B's own `s2s_access` refuses `gw.a.chat.test` before the stanza leaves B (probe S8c).
**How to avoid:** unit-test that branch of the `message` handler with a constructed stanza; e2e tests cover friends/ban refusal (D-30).

## Code Examples

### Alembic: ignore tables the app does not model (verified, probe S12)
```python
# Source: patched backend/migrations/env.py, run with alembic check against a DB holding ejabberd tables
target_metadata = Base.metadata


def include_name(name, type_, parent_names):
    return type_ != "table" or name in target_metadata.tables

# … and pass include_name=include_name to both context.configure(...) calls
```
Result: `No new upgrade operations detected.` (before: `FAILED: New upgrade operations detected: [('remove_table', Table('archive_prefs', …`). Add type hints for mypy (`name: str | None`, `type_: str`, `parent_names: dict[str, str | None]`) [ASSUMED: Alembic's hook signature types].

### Repository: one text() aggregate, bound parameters
```python
# Shape; SQL is Pattern 2 verbatim with :vhost bound
async def traffic_by_domain(self, db: AsyncSession, *, vhost: str) -> Sequence[Row]:
    return (await db.execute(FEDERATION_TRAFFIC_SQL, {"vhost": vhost})).all()
```
The rule file allows `text()` for "aggregations the ORM expresses badly, with bound params, never f-string interpolation". The class does not subclass `BaseRepository` (no model; see Anti-Patterns); record that deviation in the plan (K001).

### Policy and 403
```python
# app/policy.py (Phase 2 creates the module) — name is the planner's choice
def can_view_site_admin(user: User) -> bool:
    return user.is_admin
```
The service raises `HTTPException(403)` when it returns False (rule file Errors table). `current_user` already returns the `User` row (`backend/app/api/dependencies.py:23-24`: `async def current_user(session: UserSession = Depends(current_session)) -> User:` / `return session.user`) [VERIFIED].

### Migration for users.is_admin
```python
"""Add users.is_admin."""
def upgrade() -> None:
    op.add_column("users", sa.Column("is_admin", sa.Boolean(), server_default=sa.false(), nullable=False))
```
Model: `is_admin: Mapped[bool] = mapped_column(server_default=false())` next to the existing columns in `backend/app/models/user.py:18-22`; read schema `User` (`backend/app/schemas/user.py:88`) gains `is_admin: bool`, then `npm run gen:api` regenerates `frontend/src/api/schema.d.ts` (script in `frontend/package.json`: `"gen:api": "uv --directory ../backend run python -c …openapi() … && openapi-typescript openapi.json -o src/api/schema.d.ts"`) [VERIFIED]. Revision id follows whatever Phases 2-9 leave as head [ASSUMED].

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Manual `pg.sql` import for MAM | `update_sql_schema` creates/updates tables, default on | "added in ejabberd 23.10, and enabled by default since 24.06" [VERIFIED: ejabberd_options_doc in the 26.09.1 image] | No init SQL in compose |
| `new_sql_schema` | renamed `sql_schema_multihost` | 25.10 [VERIFIED: same source] | Default single-host schema used (no `server_host` column) |
| Two s2s connections per pair | `mod_s2s_bidi` (XEP-0288) in the stock config | added 24.10 [CITED: ejabberd modules doc] | Counts were 1 in / 1 out per side in the probe; do not double them |
| SCRAM-only assumptions | Phase 9 extauth → PLAIN on c2s | Phase 9 | Load test logins go through the backend's argon2 pool |

**Deprecated/outdated:** `mod_prometheus` is not a planning basis (STATE.md); no command lists s2s peers by name in 26.09.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Phase 8 extracts a shared user-creation function below `enforce_limit`, inserting the `usernames` registry row and raising/returning a distinguishable duplicate or retired outcome (08-CONTEXT D-11, D-17; 10-CONTEXT D-22) | Pattern 3 | Seed and load-test CLI need their own creation path (K010 violation) |
| A2 | Phase 9 provides the ejabberd admin API client in `app/services/<…>_client.py`, the A vhost and API URL settings, and an `mod_http_api` listener reachable from the compose network (09-CONTEXT D-08, Reusable Assets) | Patterns 4, 5 | Phase 10 must add the client and listener itself |
| A3 | Phase 9's derived image takes vhost and other values from env as `EJABBERD_MACRO_*` (probe proves the mechanism for `HOST`, `PEER`, `MAM_DB`, `GW`, `GW_SECRET`) and owns the friends-only switch (09-CONTEXT D-08, D-36) | Pattern 1 | Config keys for B differ; mechanics unchanged |
| A4 | Phase 2 creates `app/policy.py`, installs `radix-ui`, builds the top menu with an "Admin" slot (02-CONTEXT D-20 to D-23) | Patterns 7, Code Examples | Phase 10 adds them itself |
| A5 | Phase 7 has a dialog message-create service callable with `client_msg_id=None` and a can-post policy (02-CONTEXT D-46, 07-CONTEXT D-23 to D-26, D-40) | Pattern 6 | Bridge inbound path needs more work; time box more likely to drop |
| A6 | The Phase 9 entrypoint can load the A-only `mod_mam`/`sql_*` fragment on A alone (include plus `append_host_config`, Pattern 1) | Pattern 1, Open Question 4 | The planner needs another A-only mechanism; B must still run without `mod_mam` and without the app DB credentials (09-CONTEXT D-30, 10-CONTEXT D-01) |
| A7 | Host clients appear with a Docker gateway IP in `connected_users_info` | Pitfall 9 | Only a README wording issue |
| A8 | Idle s2s links close after ejabberd's s2s timeout, so the link counts drop to 0 when idle | Pattern 4 | Dashboard shows 0 links between tests; still a real measurement |
| A9 | slixmpp error replies are built with `msg.reply()` and the `error` sub-interface (`condition`, `text`) | Pattern 6 | Small API lookup during the bridge spike |
| A10 | slixmpp's upstream source is the poezio project (PyPI metadata has no repository URL) | Package audit | Legitimacy checkpoint takes longer |
| A11 | Phase 9 moves httpx 0.29.0 to the backend's runtime dependencies | Standard Stack | Phase 10 adds it |
| A12 | The A vhost and `conference`/`gw` subdomains are the only `*.a.chat.test` senders; subdomain exclusion via `NOT LIKE '%.' || :vhost` suffices | Pattern 2 | A new subdomain would be excluded anyway (desired) |
| A13 | Extauth login latency under the 10/s ramp stays well under slixmpp's 60 s start timeout (only argon2 timing was measured, not extauth end-to-end) | Pitfall 10 | Failed logins in the report; lower ramp |

## Open Questions

1. **What "Messages out" means on the screen (D-14 consequence)**
   - What we know: outgoing rows include refused and bounced sends; incoming rows are only accepted messages (probe S4, S7).
   - What's unclear: whether the user wants that stated or filtered.
   - Recommendation: keep D-14 unchanged and add one line under README "Interpretations and known limits": "Messages out counts messages A's users sent to that domain, including ones the peer did not accept." No code change.
2. **K029 ruling for the all-time aggregate**
   - What we know: a full pass over remote rows is inherent; 115-209 ms at 1,001,019 rows (100k remote) with `strpos`; no spill; an index does not help (probe S7). A dev-sized archive (a few load-test runs, ~1,000 rows each) is far smaller.
   - Settled: `archive` is a K029 large table (rule file: "Large means a table that grows without bound"; D-13: "Rows are never pruned"), and the rule says "Do not merge while it shows: `Seq Scan` on a large table".
   - What's unclear: whether the user accepts the Seq Scan as an explicit K029 exception.
   - Recommendation: make the user's explicit K029 exception a blocking checkpoint in the plan, before merge, with the measured plan attached; not a verification note. Optionally probe a covering index first (Pitfall 5 explains why it likely fails). No counter table (K035).
3. **Database credentials for ejabberd**
   - What we know: the probe used `chat/chat` (the compose superuser) and the `chat` database; 26.09 has no PostgreSQL schema option.
   - What's unclear: whether the security gate accepts ejabberd holding the app's DB credentials.
   - Recommendation: accept for the jam (same trust zone, credentials already in compose) and list it in the threat model; the fallback is a migration-created role with `ALTER ROLE … SET search_path`, costing a secret setting and a role-creation migration.
4. **Keeping mod_mam and the SQL credentials off server B**
   - What we know: in the probe, B with `db_type: mnesia` archived into Mnesia and logged `Mnesia backend for mod_mam is not recommended`. No decision allows that: 09-CONTEXT D-30 turns `mod_mam` off, and 10-CONTEXT D-13 turns it on for server A only.
   - Recommendation: load `mod_mam` and `sql_*` on A only (Pattern 1, A6); probe the mechanism in Wave 0 with the D-36 mapping.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker Engine | All stack checks | ✓ | 29.8.2 | — |
| Docker Compose | `docker compose run --rm loadtest`, profiles | ✓ | v5.6.0 | — |
| `ghcr.io/processone/ejabberd:26.09.1` | A, B | ✓ (pulled, arm64 native) | 26.09.1 | — |
| `postgres:18-alpine` | archive, backend tests | ✓ | 18 | — |
| slixmpp 1.17.0 wheel for cp313 aarch64/x86_64 | load test, bridge | ✓ (installed in a probe image) | 1.17.0 | — |
| uv | backend tests | ✓ | 0.11.21 (repo pins 0.13.10 in the Dockerfile) | run tests in the backend image |
| Node / npm | frontend tests, `gen:api` | ✓ | v26.12.0 / 11.20.0 (builds use node 24 image) | — |
| Host ports 5222, 5223 | reviewer Jabber clients | not probed (no host ports published by rule) | — | `XMPP_PORT`, `XMPP_B_C2S_PORT` overrides |

**Missing dependencies with no fallback:** none.
**Missing dependencies with fallback:** none.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (`backend/pyproject.toml`). Frontend: vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom. Stack: `docker compose run --rm loadtest` |
| Config file | `backend/pyproject.toml` (`[tool.pytest.ini_options]` `asyncio_mode = "auto"`); `frontend/vite.config.ts` |
| Quick run command | `cd backend && uv run pytest tests/test_api/test_admin.py tests/test_repositories/test_xmpp_archive.py -x -q` |
| Full suite command | `cd backend && uv run pytest -q && cd ../frontend && npm test` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| XMPP-05 | A↔B messages both ways | stack | `docker compose run --rm loadtest` (exit 0 needs deliveries both ways) + UAT: Gajim on 5222 and 5223 | ❌ Wave 0 (load-test module) |
| XMPP-06 | 50+50 clients, report, exit code | stack | `docker compose run --rm loadtest`; check printed parameters and two direction blocks | ❌ Wave 0 |
| XMPP-06 | Report math (percentiles; a message received after more than 30 s counts as lost, not delivered) | unit | `cd <slixmpp package> && uv run pytest -q` | ❌ Wave 0 |
| XMPP-06 | Account CLI idempotent; retired name exits non-zero | service | `uv run pytest tests/test_services/test_loadtest_accounts.py -x` | ❌ Wave 0 |
| XMPP-07 | Seed creates once; never updates; email taken or retired name → warning, no row | service | `uv run pytest tests/test_services/test_admin_seed.py -x` | ❌ Wave 0 |
| XMPP-07 | `is_admin` column migrated, `me` exposes it | migration/API | `uv run pytest tests/test_migrations.py tests/test_api/test_users.py -x` | ✅ (extend) |
| XMPP-08 | 401 anon, 403 non-admin, 200 admin with mapped rows, 503 on client error | API | `uv run pytest tests/test_api/test_admin.py -x` | ❌ Wave 0 |
| XMPP-08 | Policy decision per role | unit | `uv run pytest tests/test_policy.py -k site_admin` | ❌ (Phase 2 creates the file) |
| XMPP-09 | Counts per domain/direction/window; excludes own vhost, subdomains, groupchat | repository (real Postgres) | `uv run pytest tests/test_repositories/test_xmpp_archive.py -x` | ❌ Wave 0 |
| XMPP-09 | Statistics 503 when ejabberd down even though DB is up | API | `uv run pytest tests/test_api/test_admin.py -k unavailable` | ❌ Wave 0 |
| XMPP-08/09 | "Admin" only for admin; "Not allowed"; tabs; banner keeps last data | component | `cd frontend && npm test -- AdminPage` | ❌ Wave 0 |
| XMPP-11 | Both directions + one policy refusal (D-30) | e2e (bridge branch) | slixmpp client + web REST against the running stack | ❌ (bridge branch only) |
| XMPP-11 | `not-acceptable` >3072 bytes, `service-unavailable` foreign sender | unit (bridge branch) | `uv run pytest tests/test_services/test_bridge.py -x` | ❌ (bridge branch only) |

### Sampling Rate
- **Per task commit:** the quick run command for the touched layer.
- **Per wave merge:** full backend + frontend suites.
- **Phase gate:** full suites green, `docker compose up -d --build` then `docker compose run --rm loadtest` exits 0, K029 plan recorded, manual UAT (two real clients across A and B; admin screens with live data; non-admin refused) before `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `backend/tests/test_repositories/test_xmpp_archive.py` — creates the `archive` table with the DDL from `/opt/ejabberd/sql/pg.sql:94-112` (`CREATE TABLE archive (username text NOT NULL, timestamp BIGINT NOT NULL, peer text NOT NULL, bare_peer text NOT NULL, xml text NOT NULL, txt text, id BIGSERIAL, kind text, nick text, origin_id text, created_at TIMESTAMP NOT NULL DEFAULT now())`) inside the savepoint fixture, inserts rows in the probed XML format.
- [ ] `backend/tests/test_api/test_admin.py`, `test_services/test_admin_seed.py`, `test_services/test_loadtest_accounts.py`.
- [ ] `frontend/src/pages/AdminPage.test.tsx`.
- [ ] Load-test report unit test in the Phase 9 slixmpp package.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | Admin is an ordinary user: argon2 via the shared creation path; documented default `admin12345` is a reviewer convenience, overridable by `ADMIN_PASSWORD`, effective only on a fresh volume (D-22) |
| V3 Session Management | no change | Existing cookie sessions |
| V4 Access Control | yes | `app/policy.py` site-admin decision; 403 on both admin endpoints; UI hiding is cosmetic |
| V5 Input Validation | yes | Query params none; bridge text ≤ 3072 UTF-8 bytes (D-28); sender JID domain check; JIDs rendered as text by React |
| V6 Cryptography | limited | No custom crypto; s2s TLS optional + dialback (stock); c2s STARTTLS required (Phase 9) |
| V7 Errors and Logging | yes | Seed and bridge failures log warnings without passwords; 503 body carries no internals |
| V9 Communications | yes | Admin API and component port never published; `api_permissions` restricted to private ranges |
| V13 API | yes | Browser never reaches `mod_http_api`; backend proxies with `response_model` |

### Known Threat Patterns for ejabberd + FastAPI admin screens

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Non-admin reads Jabber IPs and JIDs | Information disclosure | Policy check, 403, test per role |
| Default site-admin credentials left unchanged | Spoofing | README Credentials row with env overrides; accepted for the jam demo |
| Load-test accounts with a shared known password are normal web users (D-12) | Spoofing | Password from a setting; README lists them; accepted per D-12 |
| A third server federating in | Spoofing / Tampering | `s2s_access` peer-only, both directions (probe S3) |
| Spoofed peer domain inside the compose network | Spoofing | Dialback verifies via DNS of the claimed domain; only compose DNS answers; accepted |
| Component secret guessed on 5347 | Elevation | Port unpublished; secret is a setting; listener only on the bridge branch |
| ejabberd holds the app DB credentials | Elevation | Same trust zone; see Open Question 3 for a dedicated role |
| SQL injection in the statistics query | Tampering | `text()` with bound `:vhost`; no user input reaches it |
| Statistics query as a load generator | DoS | Admin-only, 5 s poll, ~0.1-0.2 s at 1M rows |
| XSS via JID/resource strings on the dashboard | Tampering | React escaping; no `dangerouslySetInnerHTML` (project rule) |
| Bridge loops or impersonation | Spoofing | Component only sends from `<author>@gw…` to login JIDs; inbound sender must be a local user; policy check per message (D-26) |

## Sources

### Primary (HIGH confidence)
- Live probes on `ghcr.io/processone/ejabberd:26.09.1`, `postgres:18-alpine`, slixmpp 1.17.0 (this session; scripts in scratch `research-p10/`, not durable; load-bearing config and SQL pasted inline) — S1-S13.
- Image files read in a container: `/opt/ejabberd/sql/pg.sql` (archive DDL lines 94-117), `/usr/local/bin/ejabberdctl` (`EJABBERD_MACRO_*` handling), `ejabberd_options_doc.beam` strings (`update_sql_schema`, `sql_schema_multihost`), image config (healthcheck interval, UID 9000, `/opt/ejabberd` volume).
- ejabberd source `mod_block_strangers.erl` (26.09 tree, fetched earlier this session to scratch): `mod_opt_type(access) -> econf:acl()` and `acl:match_rule(LServer, Access, From) == allow` in `need_check`.
- ejabberd 26.09 API reference (`api.md` in scratch): `connected_users_info`, `incoming_s2s_number`, `remove_mam_for_user`, `register`, full command index.
- ejabberd 26.09 modules reference (`modules.md` in scratch): `mod_mam` options (`access_preferences`, `compress_xml`, `db_type`, `default`), `mod_block_strangers`, `mod_blocking`, `mod_s2s_bidi`.
- Repo files read this session: `backend/app/core/config.py`, `backend/app/core/lifespan.py`, `backend/app/models/user.py`, `backend/app/schemas/user.py`, `backend/app/services/auth.py`, `backend/app/services/mail_client.py`, `backend/app/api/dependencies.py`, `backend/migrations/env.py`, `backend/tests/conftest.py`, `backend/tests/test_migrations.py`, `docker-compose.yml`, `frontend/src/App.tsx`, `frontend/src/components/AppLayout.tsx`, `frontend/package.json`.
- PyPI JSON for slixmpp and httpx (versions, upload dates, wheels).

### Secondary (MEDIUM confidence)
- TanStack Query v5 useQuery reference (retry default, `refetchInterval`, data retention) — https://tanstack.com/query/v5/docs/framework/react/reference/useQuery
- GSD package-legitimacy seam verdicts (slixmpp SUS, httpx SUS, radix-ui OK).

### Tertiary (LOW confidence)
- Assumptions A1-A13 (other phases' contracts not yet built, Docker Desktop NAT display, slixmpp error-reply API).

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — pinned versions run live.
- Architecture: HIGH for ejabberd/compose/statistics; MEDIUM where it depends on Phases 2, 7, 8, 9 contracts.
- Pitfalls: HIGH — each reproduced in the probe except Pitfall 9 (assumed display detail).

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (pinned image and library versions; re-check only if a pin changes)
