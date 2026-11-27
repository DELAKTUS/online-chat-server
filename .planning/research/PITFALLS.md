# Pitfalls Research

**Domain:** Classic web chat server (rooms, DMs, friends, presence, attachments, moderation) on FastAPI + WebSockets + PostgreSQL + React/TS SPA, shipped via `docker compose up`, plus XMPP (Jabber) client access and s2s federation
**Researched:** 2026-11-27
**Confidence:** MEDIUM overall. Tiers follow the classify-confidence seam: built-in WebSearch results are LOW unless cross-checked, MEDIUM when verified; the Prosody module page was fetched directly. Core web-chat and FastAPI/WS pitfalls come mostly from training knowledge and the requirements text (not seam-classified; treat as MEDIUM, plausible but not re-verified against current docs). XMPP server, auth-bridge and federation specifics are LOW/MEDIUM: no search-provider MCPs were configured. Items tagged `[verify]` need a spike before the roadmap commits to them.

**Phase labels used below** (suggested; the roadmapper may rename):
`P1 Foundation` (compose, DB, auth, sessions) / `P2 Realtime core` (WS, presence, messages, history) / `P3 Rooms` (rooms, roles, bans, invites) / `P4 Contacts` (friends, DMs, user bans) / `P5 Attachments` / `P6 UI polish` (unread, scroll, modals) / `P7 Jabber client` / `P8 Federation` (s2s, load test, admin screens) / `P9 Release check` (clean-clone verification, runs through the whole build).

---

## Critical Pitfalls

### Pitfall 1: Reviewer cannot get a working stack from `docker compose up` on a clean clone

**What goes wrong:** The jam is judged by "clone, `docker compose up`, click". Common failures: backend starts before Postgres accepts connections; migrations never run; a `.env` file is required but gitignored; host ports (5432/80/8000/5222/5269) already taken; shell entrypoint with CRLF line endings dies with `no such file or directory` on Windows checkouts; image built for the wrong CPU arch (that one shows as `exec format error`); `pip install` of C-extension packages fails on `python:*-alpine` (musl); first build takes 10+ minutes; cookie `Secure` flag makes login silently fail over plain `http://`.

**Why it happens:** Developer machine has warm caches, a `.env`, a running Postgres, and the same arch. Nobody tests from a pristine clone.

**How to avoid:**
- `depends_on: condition: service_healthy` with a `pg_isready` healthcheck; run `alembic upgrade head` in the backend entrypoint (single backend replica, so no migration race).
- Commit working defaults (inline compose defaults; `.env.example` only for overrides). Never require a secret the reviewer must invent: generate a random `SECRET_KEY` on first boot or ship a clearly-dev default.
- `.gitattributes`: `*.sh text eol=lf`. Use `python:3.12-slim` (not alpine), multi-arch base images, multi-stage frontend build (node build, nginx serve).
- Do not publish Postgres to the host; publish one documented web port (plus XMPP ports in P7+).
- Make cookie `Secure` an env flag defaulting to off for http compose; Safari does not treat `localhost` as a secure context the way Chrome does.
- Seed a demo dataset behind an env flag (few users, a public room, a private room, a 10k-message room) so reviewers can click through at once; document credentials in README.

**Warning signs:** "works on my machine"; README needs more than 3 steps; backend logs `connection refused` on first start.

**Phase to address:** P1 sets the pattern; P9 runs `docker compose down -v && git clone <fresh> && docker compose up --build` at every milestone, ideally on a second OS/arch.

---

### Pitfall 2: Authorization enforced on REST but not on every other path (WS, files, history, live subscriptions)

**What goes wrong:** Rules (membership, room ban, user ban, owner/admin, frozen DM) are checked in one REST handler and forgotten in: the WS send handler, the history endpoint, attachment download, message edit/delete by id (IDOR) and, worst, the **live broadcast subscription**. A banned or removed user keeps receiving new messages over an already-open socket until reconnect. Files served by `StaticFiles` on the upload dir bypass all checks.

**Why it happens:** Rules scattered across handlers; WS handlers written separately from REST; broadcast groups built once at connect time.

**How to avoid:**
- One authorization module (`can_read_chat`, `can_post_chat`, `can_moderate_room`, `can_download_attachment`) used by REST, WS handlers and the file route. No inline `if member:` checks.
- On any membership/ban/role change, **mutate live subscriptions**: remove the user's sockets from the room's broadcast set and push a `room_access_lost` event. Same for user-to-user ban and room deletion.
- Attachments: store under random UUID names outside any static mount; serve through an authenticated route that checks current membership at request time. Never expose the upload dir via nginx or `StaticFiles`.
- Every message/attachment id lookup is scoped by chat membership, not just `WHERE id = ?`.
- Write a permission matrix test (role x action x chat type) early.

**Warning signs:** a banned test user still sees live messages; direct `/files/<id>` works in an incognito window; the same rule coded in two places.

**Phase to address:** P2 (central module + subscription registry designed in); P3/P4 extend; P5 applies to files.

---

### Pitfall 3: Presence computed per user instead of per connection/tab

**What goes wrong:** Spec 2.2.3: online if any tab active, AFK only when all tabs idle more than 1 minute, offline only when all tabs gone. Typical bugs: boolean `online` set on connect and cleared on any disconnect (closing one tab flips the user offline while another is open); AFK computed from one tab's timer; page reload flashes offline->online to every contact; background tabs throttled so JS idle timers fire late; a discarded/frozen tab never says goodbye, so the user stays online forever.

**Why it happens:** Presence modelled as user state, not an aggregate over connections; client timers trusted; no server heartbeat.

**How to avoid:**
- Server keeps `user_id -> {connection_id: last_activity_ts}`. Presence = aggregate: any connection active within 60 s -> online; connections exist but all idle -> AFK; none -> offline. Run the AFK sweep every 1 s (trivial at 300 users) so a transition is never delayed past the 2 s budget.
- Client sends throttled `activity` pings (mousemove/keydown/click/visibilitychange, at most every 5-10 s). The server decides AFK from timestamps via the sweep, not the client from timers.
- Server-side WS ping/pong with timeout to evict half-open connections.
- Offline needs a short grace window so a reload does not flap, but the spec requires propagation under 2 s. Tension: use a grace of about 1 s and test reload and tab-close against the 2 s budget.
- Broadcast only aggregate **transitions**, only to interested viewers (contacts + co-members), not all 300 sockets. On connect send a presence snapshot, then deltas.
- Keep "login sessions" (Sessions screen rows) distinct from "connections" (WS tabs).

**Warning signs:** closing one of two tabs makes the user offline; contacts' status flickers on reload; no test with two browser contexts.

**Phase to address:** P2 (design + Playwright two-tab test); re-verify P6 and P8.

---

### Pitfall 4: Stateless JWT (or token in localStorage) chosen, then Active Sessions and revoke are impossible

**What goes wrong:** Spec 2.2.4 needs: list sessions with browser/IP, log out selected sessions, logout current only, persistent login, natural expiry. Stateless JWT cannot list or revoke. Revoking a session does not close its live WebSockets. Behind Docker/nginx every IP shows as the proxy address. "Keep me signed in" semantics guessed.

**Why it happens:** JWT is the default FastAPI tutorial answer.

**How to avoid:**
- Server-side session table: `id`, `user_id`, hashed opaque token, `created_at`, `last_seen_at`, `expires_at`, `user_agent`, `ip`. Cookie `HttpOnly; SameSite=Lax; Path=/`, persistent `Max-Age` (spec requires persistence across browser restart).
- Store the token hash. Revoking = delete the row **and** close sockets bound to that session id.
- Behind a reverse proxy set `X-Forwarded-For` in nginx and run uvicorn with `--proxy-headers --forwarded-allow-ips` for the compose network so the Sessions screen shows real IPs. Parse User-Agent into a short label at login.
- Decide the "Keep me signed in" checkbox once (unchecked = session cookie, checked = persistent; or always persist) and record it.
- Password change/reset: revoke all other sessions.

**Warning signs:** "logout everywhere" is a TODO; Sessions screen shows `172.18.0.x` for everyone; killing a session in browser A leaves its chat live.

**Phase to address:** P1 (before any feature builds on `current_user`).

---

### Pitfall 5: Cookie-authenticated WebSocket without Origin check, or token in the URL

**What goes wrong:** Browsers attach cookies to cross-origin WS upgrades and WS has no CORS, so any web page can open an authenticated socket (cross-site WebSocket hijacking). The workaround `?token=...` puts credentials in access logs and history. Also: `accept()` before authenticating; no re-validation of long-lived sockets after logout/expiry.

**Why it happens:** Browser WebSocket API cannot set an Authorization header; people take the first hack that works.

**How to avoid:**
- Same-origin deployment (nginx serves SPA and proxies `/api` and `/ws`), session cookie, **validate `Origin` against an allowlist and reject before `accept()`** (also reject `null`). A handshake rejected before `accept()` surfaces to the browser as a plain failed connection (HTTP 403, close code 1006), so custom close codes are impossible there. Split the cases: bad Origin -> reject before accept; missing/expired session -> either accept then close with 4401 (client stops reconnecting), or have the client probe a REST session endpoint (`/api/me`) before every reconnect and stop on 401 `[verify Starlette/uvicorn behaviour in the spike]`.
- Same-origin also removes CORS and SameSite pain. For state-changing REST with cookies, `SameSite=Lax` plus an Origin check or CSRF header.
- If tickets are needed, make them short-lived and single-use, never the session secret.

**Warning signs:** `?token=` in frontend code; no `Origin` handling in the WS route; CORS `allow_origins=["*"]` with credentials.

**Phase to address:** P1/P2.

---

### Pitfall 6: In-memory connection registry plus multiple workers (or a dead socket) silently loses messages

**What goes wrong:** Hub is a Python dict of sockets. Someone adds `--workers 4`; users on different workers never see each other's messages and presence diverges. A send to an already-dead socket raises and aborts the loop so remaining recipients never get the message. A single slow client stalls the broadcast.

**Why it happens:** Scale-out reflex versus a requirement of only 300 users; the single-process assumption is never written down.

**How to avoid:**
- State the decision: **one uvicorn process, one backend container, in-memory hub** is correct for 300 users. No Redis or broker unless measured. No `--workers`.
- Per-connection bounded outbound `asyncio.Queue` plus a writer task (the likely meaning of "message queues on server" in Appendix A, not RabbitMQ/Kafka). If the queue fills, drop the socket and let it resync.
- Wrap each send; remove dead sockets on failure. `WebSocketDisconnect` is raised on receive; send to a closed socket raises other errors. Handle both.
- Persist first, broadcast after commit. DB is truth; WS is a notification channel.
- If scale-out is ever needed, PostgreSQL `LISTEN/NOTIFY` (8000-byte payload cap; send ids, not bodies) is the minimal bridge.

**Warning signs:** `--workers` in Dockerfile; hub code that `await`s each `send_text` in a plain `for` over 1000 members; no test killing a socket mid-broadcast.

**Phase to address:** P2.

---

### Pitfall 7: Lost messages across reconnect, duplicates, and ordering races

**What goes wrong:** Spec 2.5.6 says offline recipients see messages later; 3.2 needs 3 s delivery. If the client relies on live push alone, anything sent during a Wi-Fi blip, sleep or reload is lost until manual refresh. Optimistic sends show duplicates when the echo arrives. Broadcast before commit shows messages that roll back. Ordering by `created_at` reorders under ties/concurrent inserts.

**Why it happens:** Treating WS as the delivery mechanism rather than the DB.

**How to avoid:**
- Order and paginate by a monotonic `BIGINT` identity `id`, never `OFFSET` and never timestamp alone.
- Client keeps `last_seen_id` per open chat; on reconnect and on `visibilitychange` fetch `GET /chats/{id}/messages?after=<last_seen_id>` and merge idempotently by id.
- Client generates `client_msg_id` (UUID); server enforces unique `(chat_id, author_id, client_msg_id)` so retries are idempotent; client reconciles the optimistic row.
- "Offline delivery" = persistence + unread counters + history fetch. No separate delivery-queue table.
- Identity ids are assigned at insert, not commit, so a late-committing lower id can be skipped by an `after=last_seen_id` fetch. Serialise inserts per chat (`SELECT ... FOR UPDATE` on the chat row, or `pg_advisory_xact_lock(chat_id)`) or assign a per-chat sequence under that lock.
- Broadcast edit and delete events too.
- Reconnect with exponential backoff + jitter (a 300-client reconnect storm is self-inflicted DoS).

**Warning signs:** message missing after laptop sleep; same message twice after a flaky send; broadcast code placed before `commit()`.

**Phase to address:** P2.

---

### Pitfall 8: History scroll implemented naively (offset pagination, no virtualization, scroll jump)

**What goes wrong:** Spec 3.2 needs 10,000+ messages usable; 4.2 needs auto-scroll only at bottom plus infinite scroll upward. Typical: `OFFSET/LIMIT` slowing with depth; rendering every loaded row; prepending older messages jumps the viewport; scroll-to-bottom fires on every new message including while the user reads history; late image loads shift heights; the sentinel fires repeatedly and double-loads pages.

**Why it happens:** Scroll anchoring is subtle and only shows with real history.

**How to avoid:**
- Keyset: `WHERE chat_id=$1 AND id < $cursor ORDER BY id DESC LIMIT 50` with index `(chat_id, id DESC)`. No per-request `COUNT(*)`.
- Seed a 10k-20k message room as fixture and measure from the start.
- Frontend: virtualised list that supports prepend and variable heights (e.g. `react-virtuoso` `firstItemIndex`/`followOutput`), or at minimum preserve `scrollTop` via the `scrollHeight` delta after prepend, with a "stick to bottom only if within N px" flag updated on scroll. Store image width/height at upload to reserve space.
- Guard the loader with an in-flight flag; stop when the server returns fewer than a page.

**Warning signs:** DOM grows linearly with scrolling; viewport jumps on load-older; new message yanks the reader down.

**Phase to address:** P2 (cursor contract: retrofitting is painful) and P6 (UI behaviour).

---

### Pitfall 9: Room role invariants and moderation races enforced only in the UI

**What goes wrong:** "Owner is always admin", "owner cannot leave", "removal = ban", "banned cannot rejoin". Bugs: API call lets an admin demote the owner; concurrent ban/unban; join races with ban (check-then-insert TOCTOU); admin bans another admin (spec silent); account-delete cascade treats owner differently than "Delete room"; room name uniqueness case-sensitive so `General` and `general` coexist.

**Why it happens:** Rules live in React button visibility; backend trusts the caller.

**How to avoid:**
- Role transitions in one service function with a transition table; DB backs it: `UNIQUE(room_id, user_id)` on membership, `UNIQUE(room_id, user_id)` on bans, `rooms.owner_id NOT NULL`, case-insensitive unique name (`citext` or `UNIQUE (lower(name))`).
- Join = one transaction checking ban and inserting membership; `SELECT ... FOR UPDATE` on the room row for membership/role mutations.
- Resolve spec ambiguities **before** building (do not guess business rules): can an admin ban/remove another admin (recommend: only owner can); "Make admin" appears in the wireframe but not 2.4.7 (recommend support it); Settings tab edits name/description/visibility (recommend support; public->private keeps existing members); what a rejoining unbanned user sees (recommend: history visible again, spec only says hidden "in the UI" on access loss).

**Warning signs:** admin endpoint accepts any member id with no role check; no unique constraint behind the ban list; owner shown with "Remove admin" button.

**Phase to address:** P3.

---

### Pitfall 10: Delete cascades done wrong (DB vs filesystem vs live clients vs XMPP)

**What goes wrong:** Room and account delete must permanently remove messages, files and images, drop memberships, strand nobody. Typical: DB rows deleted but files stay on disk (spec says permanently); files deleted first then the transaction rolls back; connected members keep a stale room in the sidebar; account deletion leaves messages by the deleted user in other rooms with a dangling FK (history 500s); sessions and sockets of the deleted user stay alive; username/email release inconsistent.

**Why it happens:** Two storage systems with no shared transaction; spec silent about messages authored by a deleted user in rooms they do not own.

**How to avoid:**
- Order: collect file paths inside the transaction -> commit DB delete -> delete files after commit; log failures; add a startup/periodic orphan sweeper. Never delete files first.
- `ON DELETE CASCADE` from room to memberships/messages/attachments/bans/invites. For account delete decide and document: messages authored elsewhere kept with `author_id ON DELETE SET NULL` shown as "deleted user" (recommended; the spec lists only owned-room deletion). DM history kept for the other side.
- Push `room_deleted`/`account_deleted` events, close the deleted user's sockets, revoke sessions, and (P7+) remove their XMPP session.
- Test with 10k messages and 50 files in a room.

**Warning signs:** `ls uploads/` still shows files after room delete; `NULL author` crash in history; stale rooms in sidebars.

**Phase to address:** P3 (rooms), P1/P4 (account), P5 (files), P7 (XMPP).

---

### Pitfall 11: Attachment handling: path traversal, XSS, size limits, nginx body limit

**What goes wrong:** Original filename used as disk path (`../`, absolute, backslashes); `Content-Disposition` filename unescaped (header injection, broken non-ASCII); uploaded `.html`/`.svg` served inline from the app origin (stored XSS with session cookie); size limit checked after reading all into memory or trusting Content-Length; nginx `client_max_body_size` defaults to 1 MB so 20 MB uploads fail only in compose; 3 MB image vs 20 MB file limit by extension only; pasted clipboard images have generic names; message save and upload not atomic -> orphan files.

**Why it happens:** Uploads treated as a form field, not a security boundary; the nginx limit lives in a different file than the backend limit.

**How to avoid:**
- Store as `<uuid>` in a volume-mounted dir; original name only in DB (strip path parts and control chars, cap length). Emit `Content-Disposition` with RFC 5987 `filename*=UTF-8''...` (Starlette `FileResponse(filename=...)` does this).
- `X-Content-Type-Options: nosniff` always; `Content-Disposition: attachment` for everything except a raster allowlist (png/jpeg/gif/webp) confirmed by magic bytes. Never inline SVG/HTML.
- Stream to disk in chunks; abort past 20 MB (3 MB if sniffed as image); delete the partial. nginx `client_max_body_size 25m`. Test through nginx.
- Define "image" = sniffed raster MIME -> 3 MB limit; everything else 20 MB. A 5 MB PNG is rejected with a clear message.
- Prefer one multipart "send message with attachment" endpoint over upload-then-reference (else add a TTL sweeper for unattached uploads).
- Named volume writable by the non-root container user (chown in entrypoint), else `PermissionError` only in compose.
- Paste: `onPaste` with `clipboardData.files`; synthesize a timestamped name.

**Warning signs:** 413 from nginx on 2 MB files; files reachable at a static path; `.svg` renders in a tab; backend memory spikes on upload.

**Phase to address:** P5 (nginx limit chosen in P1).

---

### Pitfall 12: Friend/ban/DM state machine with races and ambiguity

**What goes wrong:** Simultaneous A->B and B->A requests make two pending rows instead of an auto-accept; pairs stored both as `(a,b)` and `(b,a)`; ban leaves a stale pending request; the frozen dialog still accepts writes through the WS path (frozen = no send/edit/delete); "cannot contact in any way" implemented only for DM; unfriend (not ban) leaves DM rules unclear; ban checks written for one direction.

**Why it happens:** Pairwise relations modelled as two directed rows without canonical ordering; the spec says "frozen" without listing operations.

**How to avoid:**
- Canonical pair: `user_low_id < user_high_id` with `UNIQUE` for friendships and for the DM chat; separate directed `user_bans(banner_id, banned_id)`. One `dm_allowed(a, b)` = friends AND no ban either direction, used by send, edit, delete, friend-request create and attachment upload (reads stay allowed on frozen history).
- Ban transaction: delete friendship, cancel pending requests both ways, push events to both users' sockets. "Frozen" is derived, not a stored flag.
- Decide and document: banned user cannot send friend requests to the banner; shared rooms unaffected (spec scope is personal); after unfriend DM history stays readable, writes blocked until re-friending.
- Friend request from a room user list uses the same service as by-username; reject self-requests; one pending request per pair.
- DM chats share the message/attachment tables and handlers with rooms via a `kind` discriminator (spec 2.5.1; one implementation per behaviour), not parallel tables.

**Warning signs:** two pending rows for one pair; ban test covers only REST send; a separate `dm_messages` table.

**Phase to address:** P4.

---

### Pitfall 13: Unread counters wrong, slow, or unsynchronised across tabs

**What goes wrong:** Unread computed by N+1 `COUNT(*)` per room/contact (20 rooms + 50 contacts per load); increments for the chat that is open and focused; reading in tab A does not clear tab B; counts diverge after reconnect; the badge returns after F5 because the server never learned of the read.

**Why it happens:** Read state kept client-side or recomputed naively.

**How to avoid:**
- Per-member `last_read_message_id` (add it with the first membership table, not as a later migration). Unread = count of `id > last_read` from others, for all chats in **one grouped query** in the bootstrap payload.
- Opening a chat (and receiving messages while open and visible) sends `mark_read(chat_id, up_to_id)`; server fans `read_state` to **all** the user's connections.
- Events for non-open chats only increment local state; reconcile on reconnect. Cap display ("99+").

**Warning signs:** badge returns after F5; two tabs disagree; bootstrap runs ~70 queries.

**Phase to address:** P2/P3 (data), P6 (UI).

---

### Pitfall 14: DB session held for the life of a WebSocket; blocking calls on the event loop

**What goes wrong:** `Depends(get_db)` (a `yield` dependency) in a WS endpoint keeps one DB connection checked out until the socket closes. 300 sockets vs default pool (5 + 10 overflow) = exhaustion and a total hang. Also: argon2/bcrypt (50-300 ms) run in `async def` freezes every socket; sync driver in async handlers; `MissingGreenlet` from lazy loads; blocking file I/O; transactions left `idle in transaction`.

**Why it happens:** HTTP-shaped patterns reused for long-lived connections; hashing looks like a pure function.

**How to avoid:**
- In WS handlers open a short session per incoming frame (`async with sessionmaker() as s:`); no connection-lifetime dependency.
- Async end-to-end: SQLAlchemy 2.x async + `asyncpg` (or psycopg3 async), `expire_on_commit=False`, explicit `selectinload`.
- Hash/verify in `asyncio.to_thread`. Use `argon2-cffi` or `bcrypt` directly; avoid `passlib` (unmaintained, known breakage with newer `bcrypt` releases) `[verify]`. bcrypt silently truncates at 72 bytes.
- Never `await file.read()` a 20 MB upload into memory.
- Size the pool deliberately and check `pg_stat_activity` in the load test.

**Warning signs:** `QueuePool limit of size 5 overflow 10 reached`; app freezes during a login burst; idle-in-transaction rows.

**Phase to address:** P1 (pattern), P2 (WS handlers); re-check P8.

---

### Pitfall 15: Identity model not made XMPP-compatible on day one

**What goes wrong:** Usernames are free-form (spaces, `@`, `/`, unicode, mixed case). JIDs (`localpart@domain/resource`) forbid whitespace and `@ / " & ' : < >` in the localpart, are case-insensitive after normalisation, and cap at 1023 bytes. Username is **immutable**, so a retroactive fix breaks user data. `Alice` and `alice` register separately.

**Why it happens:** Jabber is "last"; the schema is designed without it.

**How to avoid:**
- From the first registration form: username `^[a-z0-9._-]{3,32}$` (case-insensitive unique via `citext` or `lower()` index); reserve names (`admin`, `root`, `xmpp`, `system`).
- Email trimmed + lowercased, unique on the normalised value. Beware: `email-validator` (behind Pydantic `EmailStr`) rejects special-use domains such as `.local`, `.test` and `@localhost` `[verify]`; reviewers may type odd test emails, so choose validation leniency deliberately and seed demo users with a plain domain such as `example.com`.
- No update path for username in the service layer, not just the UI.
- Fix the XMPP domain config early; JID = `username@<home domain>`. Federation needs two domains (Pitfall 17), so add `users.xmpp_home_domain` (default: primary domain) in the first schema rather than a single global `XMPP_DOMAIN`.

**Warning signs:** registration accepts spaces; two users differing by case; no home-domain concept in the plan.

**Phase to address:** P1 (constraint), consumed by P7.

---

### Pitfall 16: Building an XMPP server in Python instead of integrating one; dual source of truth

**What goes wrong:** No mature Python XMPP *server* library exists. `slixmpp` (1.14.x as of 2026-03) is a client / XEP-0114 component library, not a server. Teams burn the jam hand-rolling stream parsing, SASL, TLS and s2s dialback inside FastAPI. The "existing library" requirement is met by running an existing **server** (Prosody or ejabberd) in compose and using `slixmpp` for load-test clients and any bridge component. Second trap: XMPP and web accounts diverge (two password stores); argon2 hashes cannot feed SASL SCRAM, which needs salted/iterated secrets; web-side delete/ban/password-change does not reach XMPP.

**Why it happens:** Spec says "use a jabber library for your stack"; the stack is Python, so people look for a Python server.

**How to avoid (`[verify by spike]`):**
- Recommended shape: XMPP server container (Prosody with `mod_auth_http`, which validates credentials via an HTTP endpoint on the FastAPI backend and supports PLAIN only; or ejabberd with an external auth script/HTTP API). FastAPI stays the single identity source. Clients use SASL PLAIN over TLS, so the server needs a certificate (generate self-signed at container start) and clients must accept it.
- Account lifecycle: the backend never writes XMPP users; the XMPP server asks the backend at login. On web-side delete/ban, kick live XMPP sessions via the server's admin API/ctl command.
- **Declare the support level early** (spec lets you choose). Recommended minimum: c2s login + 1:1 messaging + presence; federation = s2s message delivery between the two servers. MUC<->room mapping, roster<->friend requests, XEP-0191 blocking<->user bans, MAM<->history are stretch goals.
- Pick the bridging direction: (a) XMPP is a separate channel whose traffic never enters the web chat DB (cheapest; federation stats from the XMPP server). Cost of (a): XMPP 1:1 messaging bypasses spec 2.3.5 (banned user "cannot contact ... in any way") and 2.3.6 (friends only) unless the XMPP server consults the backend; either enforce it (server-side policy hook calling the backend's `dm_allowed`, `[verify]`, extra work) or record the deviation explicitly in PROJECT.md Key Decisions. Or (b) a `slixmpp` component bridge writes into the chat DB (expensive: loop prevention, remote JIDs that are not registered users, "friends only" for strangers). Choose (a) with an enforced or explicitly accepted ban/friend policy unless the user wants web<->XMPP interop, and say so in the roadmap.
- Federation identity: remote JIDs are not in `users`, so the friends-only rule cannot apply to them; define a policy (e.g. accept s2s 1:1 delivery to local users for the demo).

**Warning signs:** a plan item "implement XMPP in FastAPI"; two `users` tables; SCRAM required while hashes are argon2; no TLS certificate plan.

**Phase to address:** P7 (spike at the very start; decision recorded before code). Flag for **deeper phase research**.

---

### Pitfall 17: Federation in docker compose: DNS, TLS, domains, startup, ports

**What goes wrong:** s2s needs each server to resolve the other's domain, accept TLS with a certificate valid for that domain (strict defaults reject self-signed), and reach port 5269. In a compose network this fails because: domains like `a.chat.test` do not resolve (no SRV/DNS), self-signed certs fail validation, both servers publish the same host ports, servers start before the auth backend is healthy, and "two servers" really means two chat stacks or one backend serving two virtual hosts. Result: federation works on the developer machine with hand edits, never from a clean clone.

**Why it happens:** Federation is designed for the public internet (SRV + CA certs); a closed compose network needs deliberate replacements.

**How to avoid (`[verify by spike]`):**
- Fixed domains per server (e.g. `xmpp-a.chat.test`, `xmpp-b.chat.test`) as compose **network aliases** on one user-defined network; s2s connects via A-record fallback to port 5269.
- Trust: generate one throwaway CA at build/start, issue certs for both domains, mount the CA into both trust stores; or relax certificate validation for the two peer domains only (Prosody exposes `s2s_secure_auth` with a per-domain allowlist; ejabberd has `s2s_use_starttls` and certfile options). No global "accept anything" without calling it out.
- Decide topology up front. Recommended: **two XMPP servers (two domains), one shared chat backend/DB**. A user's home domain is `users.xmpp_home_domain` (Pitfall 15); the auth bridge receives user + host and rejects a login on the wrong domain. The load test seeds 50 users homed on A and 50 on B. Alternative, truer to "two servers" but doubling compose, is two full stacks (backend + DB each); pick the shared backend unless the user insists.
- Publish one distinct host port pair per server, or none for B except the test runner.
- Decide whether federation is on by default (recommended yes if it boots reliably; otherwise a prominently documented `--profile federation`). The default `docker compose up` must never fail because of it.
- Ship a one-command smoke script (`slixmpp` client on A messages client on B).

**Warning signs:** `certificate verify failed` / `no route to host` for the peer domain in logs; README says "add entries to /etc/hosts".

**Phase to address:** P8; domain/TLS conventions chosen in P7 so P7 clients need no rework.

---

### Pitfall 18: Federation load test (50+ clients per side) measures the wrong thing or saturates the wrong component

**What goes wrong:** 100+ simultaneous logins each trigger an HTTP auth call into FastAPI running argon2 (tens to hundreds of ms CPU each, serialised by the threadpool), so logins time out and look like XMPP failures. The XMPP server applies per-connection rate limits and connection throttling (e.g. Prosody `mod_limits` defaults) that drop test traffic. Blocking/threaded clients. Test counts "sent", not "delivered", skips latency, one direction only, and never feeds the admin screen.

**Why it happens:** Load test written once at the end under time pressure.

**How to avoid:**
- Async `slixmpp` harness: ramped logins (e.g. 10/s), 50 clients per side, numbered messages with send timestamps; report delivered/sent per direction, p50/p95/p99 latency, failures. Same-host clocks keep latency comparable.
- Protect the auth bridge: short-TTL cache of successful credential checks, sane argon2 parameters, bounded thread pool; or test users with a cheaper hash profile in the test env.
- Raise or disable XMPP rate limits in the test config; confirm in server logs that no throttling occurred.
- Ship as `docker compose run loadtest` with expected output in README; feed the same counters into the admin screens (Pitfall 19).

**Warning signs:** failures cluster at test start; high backend CPU but idle XMPP server; "100% delivered" with no timings.

**Phase to address:** P8.

---

### Pitfall 19: Jabber admin screens (connection dashboard, federation stats) with no data source

**What goes wrong:** The spec requires UI screens, but the XMPP server owns the data, not the chat DB. Teams build screens then find no endpoint, or instrument FastAPI which sees none of the XMPP traffic. Admin authorisation forgotten (any user opens `/admin/xmpp`); the spec defines no app-level "admin" outside rooms.

**Why it happens:** UI designed from the spec; data path not examined.

**How to avoid (`[verify per chosen server]`):**
- Pick the server partly by how it exposes stats: ejabberd has an admin API (`mod_http_api`: connected users, s2s sessions) and metrics; Prosody relies on community modules for stats/admin HTTP. The backend polls every few seconds and caches; the SPA polls the backend. The browser never talks to the XMPP admin API.
- Define app-level `is_admin` (seed via env, e.g. `ADMIN_USERNAMES`) checked in one dependency; separate from room admin. Put the column in the P1 schema.
- Federation stats: per remote domain messages in/out, s2s session state, errors; derive from server metrics, not by parsing logs.

**Warning signs:** dashboard with hard-coded numbers; no admin flag in the data model; endpoint returns 200 for non-admin.

**Phase to address:** P8 (admin flag in P1 schema).

---

### Pitfall 20: nginx proxy settings break the WebSocket and the SPA

**What goes wrong:** Missing `proxy_http_version 1.1` and `Upgrade`/`Connection` headers means WS never upgrades; default `proxy_read_timeout 60s` kills idle sockets (reconnect loop every minute unless the app pings more often); SPA deep links 404 on refresh without `try_files $uri /index.html`; Vite dev proxy differs from production so it works in dev only; absolute backend URLs baked into the build (`http://localhost:8000`) break when ports differ.

**How to avoid:** Single entry point (nginx) serving the built SPA and proxying `/api/` and `/ws/`; relative URLs only (WS URL derived from `location.host`); `proxy_read_timeout 3600s` plus app-level ping every 20-30 s; SPA fallback; a smoke test that the container serves the SPA and a WS handshake.

**Warning signs:** no `101` in browser network tab; drops exactly every 60 s; refresh on a nested route is blank.

**Phase to address:** P1 (proxy), P2 (WS timeout/ping).

---

## Moderate Pitfalls

### Pitfall 21: Password reset links and mail catcher
**What goes wrong:** Reset email contains `http://backend:8000/...` (unreachable from the reviewer's browser); mail catcher UI port undocumented so the reviewer cannot find the mail; tokens guessable, unhashed, multi-use or non-expiring; forgot-password reveals whether an email exists (conflicts with registration uniqueness UX, choose knowingly); old sessions survive a reset.
**Prevention:** `PUBLIC_URL` env drives the link (default `http://localhost:<web port>`); use an actively maintained catcher (Mailpit; MailHog is unmaintained) on a documented port, linked from README; `secrets.token_urlsafe(32)`, store SHA-256, 1 hour expiry, single use; SMTP by env (`SMTP_HOST/PORT/USER/PASSWORD/STARTTLS`) with the catcher as default; send off the request path (`BackgroundTasks`).
**Phase:** P1.

### Pitfall 22: Message text limit measured wrongly; unsafe rendering
**What goes wrong:** 3 KB is bytes of UTF-8; Pydantic `max_length` and JS `.length` count code points/UTF-16 units, so emoji-heavy text passes or trips wrongly; NUL (`\u0000`) crashes Postgres `text` columns (500); whitespace-only messages; `dangerouslySetInnerHTML` for linkify/emoji -> XSS.
**Prevention:** server validates `len(text.encode('utf-8')) <= 3072` and rejects `\x00`; client byte counter via `TextEncoder`; render as text (React escapes); native emoji or a lazy-loaded picker; `white-space: pre-wrap`.
**Phase:** P2.

### Pitfall 23: Replies to deleted or inaccessible messages
**What goes wrong:** Reply FK points at a message later deleted by an admin: FK error, or the quote leaks deleted text, or leaks content from a chat the viewer cannot access.
**Prevention:** `reply_to_id ... ON DELETE SET NULL` and render "Original message deleted"; validate the target is in the same chat on create; include a short quote snippet in the page query (no N+1).
**Phase:** P2.

### Pitfall 24: Edit/delete permission and propagation gaps
**What goes wrong:** Edit allowed after losing room access or in a frozen DM; admins can edit others' messages (spec: delete only); edit events not broadcast; "edited" driven by client state.
**Prevention:** nullable `edited_at` column; edit = author AND `can_post_chat`; delete = author or room admin (no admins in DMs); broadcast `message_edited`/`message_deleted`.
**Phase:** P2/P3/P4.

### Pitfall 25: Public room catalog count and search
**What goes wrong:** Member count via correlated `COUNT(*)` per room (N+1); `ILIKE '%q%'` with unescaped `%`/`_`; private rooms leaking into catalog/search; banned users shown a Join button with a cryptic error.
**Prevention:** one grouped query (`LEFT JOIN ... GROUP BY`) or a `member_count` kept in sync in the same transaction; escape wildcards; filter `visibility='public'` in one place; limit results; clear 403 text.
**Phase:** P3.

### Pitfall 26: Presence fan-out and 1000-member lists
**What goes wrong:** Every change goes to everyone; member panel resends 1000 statuses per event; React re-renders the whole member list per tick.
**Prevention:** deltas only to viewers who can see the user; coalesce in a 250-500 ms window; paginate/virtualise the member list; per-row `memo` and a keyed store (zustand/selectors) so one status change re-renders one row.
**Phase:** P2/P6.

### Pitfall 27: React WebSocket lifecycle bugs
**What goes wrong:** StrictMode double-mount opens two sockets in dev; socket created inside components reconnects on every re-render/route change; stale closures drop events; handlers accumulate; auth failure triggers infinite reconnect; backgrounded tab returns stale.
**Prevention:** one WS client singleton outside React (module or context with `useSyncExternalStore`), backoff + jitter, stop on 4401 (or when the `/api/me` probe returns 401; see Pitfall 5), dispatch events into a normalised store, resync on `visibilitychange`/reconnect.
**Phase:** P2.

### Pitfall 28: Timestamps and "years of history"
**What goes wrong:** `timestamp without time zone`, server-local time, ordering by display time.
**Prevention:** `timestamptz` UTC everywhere, ISO-8601 on the wire, browser-locale formatting, order by `id`. No partitioning at this scale; `(chat_id, id)` index suffices. Named Postgres volume so `docker compose down` (without `-v`) keeps data.
**Phase:** P1/P2.

### Pitfall 29: Weak auth hygiene around the basics
**What goes wrong:** No login rate limiting; timing differences reveal account existence; password rules only client-side; session id reused across login; reset/change leaves other sessions alive.
**Prevention:** run a hash verify against a dummy hash for unknown emails; per-IP+email in-memory limiter (single process makes this trivial); server-side validation mirroring client rules; fresh random token each login.
**Phase:** P1.

### Pitfall 30: Over-engineering for 300 users
**What goes wrong:** Redis, Celery, Kafka/RabbitMQ ("message queues on server"), microservices, Kubernetes manifests, event sourcing, partitioned tables, object store. Compose, boot time and failure modes grow; the few-days timeline is lost.
**Prevention:** one backend, one Postgres, one nginx, one mail catcher (+ XMPP servers later). In-process `asyncio` queues. Revisit only if the load test shows a bottleneck.
**Phase:** all, P1 architecture decision.

### Pitfall 31: "Done" claimed without end-to-end evidence
**What goes wrong:** Unit tests pass while real flows (two tabs, ban while connected, 20 MB upload through nginx, federation from a clean clone) fail. AI-agent-driven builds are especially prone to declaring phases complete from code inspection.
**Prevention:** per phase, a scripted click-through checklist traceable to spec sections (see checklist below); Playwright with two browser contexts for presence/ban/unread; Starlette `TestClient` WS tests for hub behaviour; run the checklist against the **compose** stack, not the dev server.
**Phase:** every phase; P9 gate.

---

## Minor Pitfalls

### Pitfall 32: Source-document ambiguities left unresolved
Right vs left sidebar (4.1.1 vs wireframe), "Make admin" missing in 2.4.7, Settings tab room editing, "Keep me signed in" semantics, which operations "frozen" blocks. **Prevention:** settle each in the first phase discussion, record in PROJECT.md Key Decisions; where prose and wireframe conflict follow the wireframe unless the user says otherwise (reviewers click against it). **Phase:** P1 discussion.

### Pitfall 33: Status indicators and modal accessibility
Status by colour only (wireframe uses filled, half, hollow glyphs: keep them); no `aria-label`; modals without focus trap/Escape. **Prevention:** glyph plus text label; a dialog primitive with focus management. **Phase:** P6.

### Pitfall 34: Bundle and build weight
Emoji picker or UI kit bloats the SPA and slows `docker compose up --build`. **Prevention:** lazy-load the picker; native emoji; lockfile and `npm ci`. **Phase:** P6.

### Pitfall 35: Slow shutdown with open sockets
`docker compose stop` sends SIGTERM; uvicorn waits on WS clients until the kill timeout. **Prevention:** `--timeout-graceful-shutdown`, close sockets with 1001 on shutdown; clients reconnect with backoff. **Phase:** P2.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Free-form usernames | Faster registration form | Cannot map to JIDs; immutable field blocks migration | Never |
| Stateless JWT only | Quick auth | No session list/revoke, cannot kill live WS | Never (spec needs session management) |
| Permission checks inline per handler | Faster first handler | Drift between REST/WS/file paths; ban holes | Never |
| `OFFSET` pagination | Trivial query | Slow deep history; duplicates while scrolling | Never |
| Serving uploads via static mount | Zero code | Auth bypass, stored XSS | Never |
| Separate DM tables/handlers | Looks simpler on paper | Duplicated logic, feature drift | Never |
| In-memory hub, single worker | No broker | Not horizontally scalable | Acceptable (300 users); document |
| Derived "frozen" DM state | One source of truth | Slightly more joins | Preferred |
| Hard-delete messages | Simple; spec allows | No audit trail | Acceptable (spec: not recoverable) |
| Seed/demo data on by default | Reviewer convenience | Known credentials in real deployments | Acceptable if env-gated and documented |
| Self-signed TLS for XMPP | Works offline | Client warnings, s2s trust config | Acceptable in compose demo; document |
| Skip XMPP MUC/roster/MAM | Saves days | Less "full" Jabber | Acceptable (spec: choose support level) |

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Postgres (asyncpg/SQLAlchemy) | One session per WS connection; lazy loading in async; default pool | Session per frame; `selectinload`; pool sized for load test |
| Alembic | Hand-edited autogenerate never checked; migrations at import time | `alembic upgrade head` in entrypoint after DB health; commit versions |
| nginx | No WS upgrade headers; 1 MB body limit; 60 s read timeout; no SPA fallback | Explicit `/ws/` location, `client_max_body_size 25m`, long read timeout, `try_files` |
| Mailpit/SMTP | Link host `backend`; UI port unknown | `PUBLIC_URL` env; document UI port; env switch to real SMTP |
| XMPP server (Prosody/ejabberd) | Treating FastAPI as the XMPP server; duplicate account stores | Server handles protocol; backend authenticates via HTTP/external script (`[verify]`) |
| XMPP TLS | No cert so clients refuse PLAIN; s2s peers reject self-signed | Generate cert/CA at start; trust CA on both servers |
| slixmpp | Blocking harness; assuming it is a server | Async clients; use for load test and optional component bridge |
| Docker volumes | Upload dir owned by root -> `PermissionError`; `down -v` wipes data | chown in entrypoint; named volumes; document `-v` |
| Browser clipboard | Assuming pasted file has real name/type | `clipboardData.files`, synthesize name, sniff type server-side |

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| `OFFSET` pagination | Slow scroll-up in big rooms | Keyset on `(chat_id, id)` | ~10k+ messages per room (the spec's floor) |
| Rendering all loaded messages | Janky scroll, memory growth | Virtualised list | A few thousand DOM rows |
| Presence broadcast to everyone | CPU spike, UI churn | Interested viewers, coalescing | 300 users with rooms of 1000 |
| N+1 unread/count queries | Slow bootstrap | Grouped queries, `last_read_message_id` | 20 rooms + 50 contacts per user |
| argon2 on event loop / login burst | App freezes, XMPP logins time out | Threadpool, bounded concurrency, auth-bridge cache | Burst of 100 clients |
| Sequential `await send` per socket | One slow client stalls room | Bounded per-connection queue + writer task | Rooms of ~100+ with a laggy client |
| DB connection per WS | Pool exhaustion | Per-frame sessions | ~15 concurrent sockets on default pool |
| File fully buffered in memory | Memory spike | Chunked stream to disk | A few concurrent 20 MB uploads |
| Reconnect storm | Backend flapping after restart | Backoff + jitter | 300 clients |

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| No WS `Origin` check with cookie auth | Cross-site WebSocket hijacking | Origin allowlist before `accept()` |
| Token in WS query string | Credentials in logs/history | Cookie auth or single-use ticket |
| Banned user keeps live subscription | Data leak after revoke | Mutate hub subscriptions on every access change |
| IDOR on message/attachment/room ids | Read/delete others' data | Scope by membership via central authz |
| Upload served inline with original type | Stored XSS (HTML/SVG) | `attachment` disposition + `nosniff`, raster allowlist |
| Path from user-supplied filename | Arbitrary file write/read | UUID storage names |
| Reset token guessable/unhashed | Account takeover | Hashed, single-use, expiring, long random |
| Sessions not revoked on password reset | Persistent attacker access | Revoke others on reset/change |
| XMPP auth bridge endpoint public | Credential oracle / brute force | Internal network only, shared-secret header, rate limit |
| s2s trust disabled globally | MITM in real deployment | Relax only the two peer domains; document |
| `Secure` cookie flag mismatched to http | Login silently fails | Env-controlled; default off for compose over http |
| Default `SECRET_KEY` shipped | Forged sessions if deployed | Random generation at first boot or loud README warning |

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Auto-scroll on every new message | Cannot read old messages | Stick to bottom only near bottom; "new messages" chip |
| Layout jump on loading older | Disorienting | Preserve anchor on prepend |
| Unread badge returns after reload | Looks broken | Server-side read marker |
| Presence flicker on reload | Contacts see flapping | Short offline grace |
| No feedback on failed send (3 KB, 20 MB) | Silent loss | Inline errors, byte counter, pre-upload size check |
| Moderation actions without confirmation | Accidental room delete | Modal confirm; type room name for delete |
| Cryptic ban error | Confusion in demo | Clear 403 text ("You are banned from this room") |
| Wireframe deviations | Reviewer thinks requirement missing | Match wireframe labels: top menu items, Manage Room tabs, "Replying to: Bob x" |

## "Looks Done But Isn't" Checklist

- [ ] **Sign out:** ends only the current session; second browser stays logged in; Sessions screen lists both with distinct browser/IP.
- [ ] **Session revoke:** revoking from another browser closes its live socket within seconds.
- [ ] **Multi-tab presence:** two tabs; close one stays online; idle both over 1 min gives AFK; close both gives offline in under 2 s.
- [ ] **Ban while connected:** banned user stops receiving live messages immediately and cannot fetch files by URL.
- [ ] **Room delete:** files gone from disk, members' sidebars update live, URLs 404.
- [ ] **Account delete:** owned rooms and files gone; membership elsewhere gone; username/email rule as documented; sockets and XMPP session closed.
- [ ] **Owner invariants:** a raw API call (not the UI) cannot demote/ban/remove the owner or let them leave.
- [ ] **20 MB / 3 MB limits:** tested through nginx; over-limit rejected cleanly; pasted image works; filenames with spaces/unicode/`../` handled.
- [ ] **Frozen DM:** after ban, history readable, send/edit/delete blocked on REST and WS.
- [ ] **10k-message room:** infinite scroll to the top stays smooth; no jump; autoscroll respected.
- [ ] **Offline delivery:** send to a logged-out friend; on login they see message and unread badge.
- [ ] **Reconnect:** restart backend container; clients reconnect with no duplicate or missing messages.
- [ ] **Password reset:** email appears in the catcher; link opens from the host browser; token single-use.
- [ ] **Clean clone:** `docker compose up` from a fresh clone, no `.env`, Windows/Mac/Linux line endings; app on the documented URL.
- [ ] **XMPP:** a real client (Gajim/Conversations/Pidgin) connects with web credentials; message reaches the other client; wrong password rejected.
- [ ] **Federation:** A->B and B->A from compose with no manual host edits; load test prints delivered/sent and latencies; admin screens show the same numbers.
- [ ] **Admin screens:** non-admin gets 403.

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Free-form usernames shipped | HIGH | Normalise/rename migration (immutability broken), update uniqueness; do before real users |
| Stateless JWT chosen | MEDIUM | Add sessions table, put session id in claim, check server-side on every request |
| Scattered authz | MEDIUM | Extract module, add permission-matrix tests, route all handlers through it |
| `OFFSET` history | LOW/MEDIUM | Add cursor endpoint + index; update client loader |
| Uploads in static dir | MEDIUM | Move to private dir, add authenticated route |
| XMPP built into FastAPI | HIGH | Drop; adopt Prosody/ejabberd with auth bridge |
| Presence per user, not per tab | MEDIUM | Introduce connection registry; migrate hub API |
| Federation TLS/DNS failing | MEDIUM | Own CA + aliases, or relax validation for the two peer domains |
| Orphaned files | LOW | Sweeper comparing disk against `attachments` |

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| 1 Compose from clean clone | P1, re-run P9 | Fresh-clone `docker compose up` on a second machine |
| 2 Authorization on all paths | P2 design, P3-P5 | Permission matrix test; banned-socket test; direct URL test |
| 3 Presence per connection | P2 | Playwright two-context test; under 2 s timing |
| 4 Server-side sessions | P1 | Sessions screen with two browsers; revoke closes WS |
| 5 WS Origin/auth | P1/P2 | Cross-origin handshake rejected |
| 6 Hub design | P2 | Kill-socket-mid-broadcast test; no `--workers` |
| 7 Reconnect/ordering | P2 | Restart backend; no loss/dupes |
| 8 History/scroll | P2 + P6 | 10k fixture, manual scroll checks |
| 9 Room roles | P3 | API-level role tests |
| 10 Delete cascades | P3, P1, P5, P7 | Disk listing after delete |
| 11 Attachments | P5 (nginx limit P1) | Upload matrix through nginx |
| 12 Friends/bans/DM | P4 | Mutual-request race test; frozen DM WS test |
| 13 Unread | P2/P3 data, P6 UI | Two-tab clear; reload persistence |
| 14 Async/DB/blocking | P1/P2, load in P8 | `pg_stat_activity` under 300 sockets |
| 15 XMPP-compatible identity | P1 | Username constraint test |
| 16 Jabber architecture | P7 spike first | Real XMPP client login with web credentials |
| 17 Federation compose | P8 | Clean-clone A<->B message |
| 18 Load test | P8 | Printed delivered/latency report both directions |
| 19 Jabber admin data | P8 | Dashboard numbers match load-test output; 403 for non-admin |
| 20 nginx/SPA | P1/P2 | WS `101`, 60 s idle survives, deep-link refresh |
| 21 Reset/mail | P1 | Link opens from host browser |
| 22-24 Message rules | P2/P3/P4 | Unit tests on bytes/emoji, reply deletion, edit permissions |
| 25-26 Catalog/presence fan-out | P3/P2 | Query-count check; 1000-member fixture |
| 27 React WS lifecycle | P2 | StrictMode dev check; one socket in network tab |
| 28-29 Time/auth hygiene | P1/P2 | Review checklist |
| 30 Over-engineering | P1 decision | Compose has no broker services |
| 31 Evidence-based "done" | all, P9 | Checklist run against compose stack |
| 33 Status glyph/modal accessibility | P6 | Keyboard-only pass over modals |
| 34 Bundle weight | P6 | Build time and bundle size check |
| 35 Graceful shutdown | P2 | `docker compose stop` completes in a few seconds |
| 32 Spec ambiguities | P1 discussion | Decisions recorded in PROJECT.md |

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| P1 Foundation | Free-form usernames, stateless auth, missing nginx WS/body config, cookie flags | Constraints and session table first; proxy template with WS + 25 MB |
| P2 Realtime core | Per-user presence; DB session per WS; offset history; no gap recovery | Connection registry, per-frame sessions, keyset + `after` fetch |
| P3 Rooms | Invariants in UI only; cascade/disk drift; spec ambiguities | Service-layer role transitions, delete-after-commit, recorded decisions |
| P4 Contacts/DMs | Mutual-request race; frozen state only on REST | Canonical pair rows, single `dm_allowed` |
| P5 Attachments | Static serving, size limits, XSS | Authenticated route, streamed limits, `nosniff` |
| P6 UI polish | Scroll anchoring, unread sync, member-list re-render | Virtualised list, server read markers, memoised rows |
| P7 Jabber client | Building a server in Python; dual account stores; TLS | Integrate Prosody/ejabberd, HTTP/external auth, generated cert, declared support level |
| P8 Federation | DNS/TLS in compose, auth bridge as load-test bottleneck, no stats source | Aliases + throwaway CA, async harness with ramp, server metrics for dashboard |
| P9 Release | Works only on the dev machine | Fresh-clone matrix on OS/arch; README with credentials and ports |

## Sources

- `.planning/reference/requirements-v4.txt` and `.planning/PROJECT.md`: requirements, open points, wireframes. HIGH for what the spec says.
- WebSearch (2026-11-27): slixmpp is a client/XEP-0114 component library and no Python XMPP server turned up; latest release seen 1.14.1 (March 2026, Codeberg poezio/slixmpp). LOW (search summary only; seam tier for unverified websearch).
- Prosody `mod_auth_http` community module page, fetched directly (https://modules.prosody.im/mod_auth_http): `authentication = "http"`, `http_auth_url`, optional `http_auth_credentials`, `plain_test` SASL profile only, alpha, Prosody 0.11.0+. MEDIUM.
- ejabberd docs, Authentication (https://docs.ejabberd.im/admin/configuration/authentication/): external auth methods, per-vhost overrides. LOW (search summary; syntax varies by version; ejabberd `mod_http_api` not yet fetched).
- Prosody Docker (https://github.com/prosody/prosody-docker): strict `s2s_secure_auth` default noted in results. LOW.
- WebSocket security guides on cross-site hijacking (websocket.org/guides/security, HackTricks): cookies sent on cross-origin upgrades, Origin check required, authenticate before accept. LOW (search summaries; widely documented attack, consistent across sources).
- Training knowledge (FastAPI `yield` dependency lifetime in WS, asyncpg pool exhaustion, passlib/bcrypt incompatibility, nginx WS and `client_max_body_size` defaults, `email-validator` special-use domains, PostgreSQL `LISTEN/NOTIFY` 8000-byte limit, JID localpart rules per RFC 7622). Not seam-classified; items tagged `[verify]` are LOW and must be confirmed in the relevant phase research.

---
*Pitfalls research for: classic web chat server + XMPP client access and federation (FastAPI/WS/Postgres/React, docker compose)*
*Researched: 2026-11-27*
